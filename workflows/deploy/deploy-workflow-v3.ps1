param(
    [Parameter(Mandatory=$true)]
    [string]$WorkflowId,

    [Parameter(Mandatory=$true)]
    [string]$PatchFile,

    [string]$DbUser = "toyota_user",
    [string]$DbName = "toyota_os",
    [string]$PgContainer = "toyota_postgres",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Info($msg)  { Write-Host "[INFO] $msg" -ForegroundColor Cyan }
function Ok($msg)    { Write-Host "[ OK ] $msg" -ForegroundColor Green }
function Warn($msg)  { Write-Host "[WARN] $msg" -ForegroundColor Yellow }
function Fail($msg)  { Write-Host "[FAIL] $msg" -ForegroundColor Red }

function DefaultValue {
    param($Value, $Fallback)
    if ($null -eq $Value) { return $Fallback }
    if ($Value -is [string] -and $Value -eq "") { return $Fallback }
    return $Value
}

function Read-JsonFile {
    param([string]$Path)
    return (Get-Content $Path -Raw | ConvertFrom-Json)
}

function Write-JsonFile {
    param([string]$Path, $Object)

    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }

    $Object | ConvertTo-Json -Depth 100 | Set-Content -Path $Path -Encoding UTF8
}

function Invoke-PsqlScalar {
    param(
        [string]$Sql,
        [string]$PgContainer,
        [string]$DbUser,
        [string]$DbName
    )

    $tmp = [System.IO.Path]::GetTempFileName()
    try {
        Set-Content -Path $tmp -Value $Sql -Encoding UTF8
        $result = Get-Content $tmp | docker exec -i $PgContainer psql -U $DbUser -d $DbName -t -A -v ON_ERROR_STOP=1 -f -
        if ($LASTEXITCODE -ne 0) {
            throw "psql failed with exit code $LASTEXITCODE"
        }
        return ($result -join "`n").Trim()
    }
    finally {
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-Psql {
    param(
        [string]$Sql,
        [string]$PgContainer,
        [string]$DbUser,
        [string]$DbName
    )

    $tmp = [System.IO.Path]::GetTempFileName()
    try {
        Set-Content -Path $tmp -Value $Sql -Encoding UTF8
        $result = Get-Content $tmp | docker exec -i $PgContainer psql -U $DbUser -d $DbName -v ON_ERROR_STOP=1 -f -
        if ($LASTEXITCODE -ne 0) {
            throw "psql failed with exit code $LASTEXITCODE"
        }
        return $result
    }
    finally {
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
}

function ConvertTo-HashtableDeep {
    param($InputObject)

    if ($null -eq $InputObject) { return $null }

    if ($InputObject -is [System.Collections.IEnumerable] -and $InputObject -isnot [string]) {
        $arr = @()
        foreach ($item in $InputObject) {
            $arr += ,(ConvertTo-HashtableDeep $item)
        }
        return $arr
    }

    if ($InputObject.PSObject -and $InputObject.PSObject.Properties.Count -gt 0) {
        $hash = @{}
        foreach ($prop in $InputObject.PSObject.Properties) {
            $hash[$prop.Name] = ConvertTo-HashtableDeep $prop.Value
        }
        return $hash
    }

    return $InputObject
}

function Get-WorkflowRow {
    param(
        [string]$Id,
        [string]$PgContainer,
        [string]$DbUser,
        [string]$DbName
    )

    $sql = @"
SELECT row_to_json(t)
FROM (
    SELECT id, name, nodes, connections, settings
    FROM workflow_entity
    WHERE id = '$Id'
) t;
"@

    $json = Invoke-PsqlScalar -Sql $sql -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName
    if (-not $json) {
        throw "Workflow '$Id' not found."
    }

    return ($json | ConvertFrom-Json)
}

function Get-NodeNames {
    param($Nodes)
    return @($Nodes | ForEach-Object { $_.name })
}

function Find-NodeIndexByName {
    param(
        $Nodes,
        [string]$Name
    )

    $nodeArray = @($Nodes)
    for ($i = 0; $i -lt $nodeArray.Count; $i++) {
        if ($nodeArray[$i].name -eq $Name) { return $i }
    }
    return -1
}

function Upsert-Node {
    param(
        [ref]$Nodes,
        $Node
    )

    if (-not $Node.name) {
        throw "Node patch missing name."
    }

    $nodeArray = @($Nodes.Value)
    $idx = Find-NodeIndexByName -Nodes $nodeArray -Name $Node.name

    if ($idx -ge 0) {
        Info "Updating node '$($Node.name)'"
        $nodeArray[$idx] = $Node
    } else {
        Info "Adding node '$($Node.name)'"
        $nodeArray += $Node
    }

    $Nodes.Value = $nodeArray
}

function Remove-Node {
    param(
        [ref]$Nodes,
        [ref]$Connections,
        [string]$Name
    )

    Info "Removing node '$Name'"
    $Nodes.Value = @($Nodes.Value | Where-Object { $_.name -ne $Name })

    if ($Connections.Value.ContainsKey($Name)) {
        $Connections.Value.Remove($Name)
    }

    foreach ($source in @($Connections.Value.Keys)) {
        foreach ($connType in @($Connections.Value[$source].Keys)) {
            $groups = @($Connections.Value[$source][$connType])
            for ($i = 0; $i -lt $groups.Count; $i++) {
                $groups[$i] = @($groups[$i] | Where-Object { $_.node -ne $Name })
            }
            $Connections.Value[$source][$connType] = $groups
        }
    }
}

function Ensure-ConnectionSlot {
    param(
        [ref]$Connections,
        [string]$Source,
        [string]$Type,
        [int]$SourceIndex
    )

    if (-not $Connections.Value.ContainsKey($Source)) {
        $Connections.Value[$Source] = @{}
    }

    if (-not $Connections.Value[$Source].ContainsKey($Type)) {
        $Connections.Value[$Source][$Type] = @()
    }

    $currentGroups = @($Connections.Value[$Source][$Type])
    while ($currentGroups.Count -le $SourceIndex) {
        $currentGroups += ,@()
    }
    $Connections.Value[$Source][$Type] = $currentGroups
}

function Add-Edge {
    param(
        [ref]$Connections,
        [string]$Source,
        [int]$SourceIndex,
        [string]$Target,
        [int]$TargetIndex,
        [string]$Type = "main"
    )

    Ensure-ConnectionSlot -Connections ([ref]$Connections.Value) -Source $Source -Type $Type -SourceIndex $SourceIndex

    $currentGroups = @($Connections.Value[$Source][$Type])
    $currentEdges = @($currentGroups[$SourceIndex])

    $existing = @(
        $currentEdges | Where-Object {
            $_.node -eq $Target -and $_.index -eq $TargetIndex -and $_.type -eq $Type
        }
    )

    if ($existing.Count -eq 0) {
        Info "Adding edge $Source[$SourceIndex] -> $Target[$TargetIndex]"
        $currentEdges += @{
            node  = $Target
            type  = $Type
            index = $TargetIndex
        }
        $currentGroups[$SourceIndex] = $currentEdges
        $Connections.Value[$Source][$Type] = $currentGroups
    }
}

function Remove-Edge {
    param(
        [ref]$Connections,
        [string]$Source,
        [int]$SourceIndex,
        [string]$Target,
        [int]$TargetIndex,
        [string]$Type = "main"
    )

    if (-not $Connections.Value.ContainsKey($Source)) { return }
    if (-not $Connections.Value[$Source].ContainsKey($Type)) { return }

    $currentGroups = @($Connections.Value[$Source][$Type])
    if ($currentGroups.Count -le $SourceIndex) { return }

    Info "Removing edge $Source[$SourceIndex] -> $Target[$TargetIndex]"
    $currentGroups[$SourceIndex] = @(
        $currentGroups[$SourceIndex] | Where-Object {
            -not ($_.node -eq $Target -and $_.index -eq $TargetIndex -and $_.type -eq $Type)
        }
    )
    $Connections.Value[$Source][$Type] = $currentGroups
}

function Test-Edge {
    param(
        $Connections,
        [string]$Source,
        [string]$Target
    )

    if (-not $Connections.ContainsKey($Source)) { return $false }
    if (-not $Connections[$Source].ContainsKey("main")) { return $false }

    foreach ($group in @($Connections[$Source]["main"])) {
        foreach ($edge in @($group)) {
            if ($edge.node -eq $Target) { return $true }
        }
    }

    return $false
}

function Get-SendCapableNodes {
    param($Nodes)

    $hits = @()
    foreach ($node in @($Nodes)) {
        $type = [string]$node.type
        $name = [string]$node.name

        if (
            $type -match "twilio" -or
            $type -match "gmail" -or
            $type -match "emailSend" -or
            $name -match "^Send " -or
            $name -eq "Send Message"
        ) {
            $hits += $node
        }
    }

    return $hits
}

function Validate-Workflow {
    param(
        $Workflow,
        $PatchSpec
    )

    $errors = New-Object System.Collections.Generic.List[string]
    $nodeNames = @(Get-NodeNames $Workflow.nodes)

    $dupes = $nodeNames | Group-Object | Where-Object { $_.Count -gt 1 }
    foreach ($dup in $dupes) {
        $errors.Add("Duplicate node name: $($dup.Name)")
    }

    $nodeSet = @{}
    foreach ($name in $nodeNames) { $nodeSet[$name] = $true }

    foreach ($source in @($Workflow.connections.Keys)) {
        if (-not $nodeSet.ContainsKey($source)) {
            $errors.Add("Connection source '$source' is missing as a node.")
        }

        foreach ($connType in @($Workflow.connections[$source].Keys)) {
            $connGroups = @($Workflow.connections[$source][$connType])
            foreach ($group in $connGroups) {
                foreach ($edge in @($group)) {
                    if (-not $nodeSet.ContainsKey($edge.node)) {
                        $errors.Add("Connection target '$($edge.node)' from '$source' is missing as a node.")
                    }
                }
            }
        }
    }

    foreach ($name in @($PatchSpec.requiredNodes)) {
        if (-not $nodeSet.ContainsKey($name)) {
            $errors.Add("Required node missing: $name")
        }
    }

    foreach ($name in @($PatchSpec.forbiddenNodes)) {
        if ($nodeSet.ContainsKey($name)) {
            $errors.Add("Forbidden node present: $name")
        }
    }

    foreach ($edge in @($PatchSpec.requiredEdges)) {
        if (-not (Test-Edge -Connections $Workflow.connections -Source $edge.source -Target $edge.target)) {
            $errors.Add("Required edge missing: $($edge.source) -> $($edge.target)")
        }
    }

    foreach ($edge in @($PatchSpec.forbiddenEdges)) {
        if (Test-Edge -Connections $Workflow.connections -Source $edge.source -Target $edge.target) {
            $errors.Add("Forbidden edge present: $($edge.source) -> $($edge.target)")
        }
    }

    $sendCapableNodes = @(Get-SendCapableNodes -Nodes $Workflow.nodes)
    $isSafetyWorkflow = ([string]$Workflow.name -eq "toyota_message_safety_control")

    if (-not $isSafetyWorkflow) {
        foreach ($node in $sendCapableNodes) {
            $errors.Add("Send-capable node outside safety workflow: $($node.name) [$($node.type)]")
        }
    }

    return $errors
}

function Apply-Patch {
    param(
        $Workflow,
        $PatchSpec
    )

    $patched = [ordered]@{
        id          = $Workflow.id
        name        = $Workflow.name
        nodes       = @($Workflow.nodes)
        connections = ConvertTo-HashtableDeep $Workflow.connections
        settings    = ConvertTo-HashtableDeep $Workflow.settings
    }

    if ($PatchSpec.renameTo) {
        Info "Renaming workflow to '$($PatchSpec.renameTo)'"
        $patched.name = $PatchSpec.renameTo
    }

    if ($PatchSpec.nodeOps) {
        foreach ($op in $PatchSpec.nodeOps) {
            switch ($op.op) {
                "upsert" { Upsert-Node -Nodes ([ref]$patched.nodes) -Node $op.node }
                "remove" { Remove-Node -Nodes ([ref]$patched.nodes) -Connections ([ref]$patched.connections) -Name $op.name }
                default  { throw "Unsupported node op: $($op.op)" }
            }
        }
    }

    if ($PatchSpec.connectionOps) {
        foreach ($op in $PatchSpec.connectionOps) {
            $edgeType = DefaultValue $op.type "main"

            switch ($op.op) {
                "add" {
                    Add-Edge -Connections ([ref]$patched.connections) `
                        -Source $op.source `
                        -SourceIndex ([int]$op.sourceIndex) `
                        -Target $op.target `
                        -TargetIndex ([int]$op.targetIndex) `
                        -Type $edgeType
                }
                "remove" {
                    Remove-Edge -Connections ([ref]$patched.connections) `
                        -Source $op.source `
                        -SourceIndex ([int]$op.sourceIndex) `
                        -Target $op.target `
                        -TargetIndex ([int]$op.targetIndex) `
                        -Type $edgeType
                }
                "replaceAllFromNode" {
                    Info "Replacing all outgoing connections for '$($op.source)'"
                    $patched.connections[$op.source] = ConvertTo-HashtableDeep $op.connections
                }
                default {
                    throw "Unsupported connection op: $($op.op)"
                }
            }
        }
    }

    $patched.nodes = @($patched.nodes)
    return [pscustomobject]$patched
}

function Update-WorkflowEntity {
    param(
        $WorkflowObject,
        [string]$PgContainer,
        [string]$DbUser,
        [string]$DbName
    )

    $nameEscaped = [string]$WorkflowObject.name
    $nameEscaped = $nameEscaped.Replace("'", "''")

    $nodesJson = ($WorkflowObject.nodes | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")
    $connJson = ($WorkflowObject.connections | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")
    $settingsJson = ($WorkflowObject.settings | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")

    $sql = @"
UPDATE workflow_entity
SET
  name = '$nameEscaped',
  nodes = '$nodesJson'::json,
  connections = '$connJson'::json,
  settings = '$settingsJson'::json,
  "updatedAt" = NOW()
WHERE id = '$($WorkflowObject.id)';
"@

    Invoke-Psql -Sql $sql -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName | Out-Null
}

$patchSpec = Read-JsonFile -Path $PatchFile
$current = Get-WorkflowRow -Id $WorkflowId -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName

$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$backupDir = ".\workflow_backups"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

$beforeFile = Join-Path $backupDir "$WorkflowId.$ts.before.json"
$previewFile = Join-Path $backupDir "$WorkflowId.$ts.preview.json"

Write-JsonFile -Path $beforeFile -Object $current
Ok "Backup saved: $beforeFile"

$patched = Apply-Patch -Workflow $current -PatchSpec $patchSpec
Write-JsonFile -Path $previewFile -Object $patched
Ok "Preview saved: $previewFile"

$errors = @(Validate-Workflow -Workflow $patched -PatchSpec $patchSpec)
if ($errors.Count -gt 0) {
    Fail "Validation failed before deploy:"
    $errors | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }
    exit 1
}

if ($DryRun) {
    Ok "Dry run passed. No database changes applied."
    exit 0
}

try {
    Update-WorkflowEntity -WorkflowObject $patched -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName
    Ok "Workflow updated in Postgres"

    $reloaded = Get-WorkflowRow -Id $WorkflowId -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName
    $postErrors = @(Validate-Workflow -Workflow $reloaded -PatchSpec $patchSpec)

    if ($postErrors.Count -gt 0) {
        Fail "Post-deploy validation failed. Rolling back."
        $postErrors | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }

        Update-WorkflowEntity -WorkflowObject $current -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName
        Warn "Rollback complete"
        exit 1
    }

    Ok "Deploy successful"
}
catch {
    Fail $_.Exception.Message
    Warn "Rolling back to backup"
    Update-WorkflowEntity -WorkflowObject $current -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName
    Warn "Rollback complete"
    exit 1
}
