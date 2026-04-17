param(
    [Parameter(Mandatory=$true)]
    [string]$WorkflowId,

    [Parameter(Mandatory=$true)]
    [string]$PatchFile,

    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Msg($label, $text, $color="White") {
    Write-Host "[$label] $text" -ForegroundColor $color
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
    param([string]$Sql)

    $tmp = [System.IO.Path]::GetTempFileName()
    try {
        Set-Content -Path $tmp -Value $Sql -Encoding UTF8
        $result = Get-Content $tmp | docker exec -i toyota_postgres psql -U toyota_user -d toyota_os -t -A -v ON_ERROR_STOP=1 -f -
        return ($result -join "`n").Trim()
    }
    finally {
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-Psql {
    param([string]$Sql)

    $tmp = [System.IO.Path]::GetTempFileName()
    try {
        Set-Content -Path $tmp -Value $Sql -Encoding UTF8
        Get-Content $tmp | docker exec -i toyota_postgres psql -U toyota_user -d toyota_os -v ON_ERROR_STOP=1 -f -
    }
    finally {
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    }
}

function Get-WorkflowRow {
    param([string]$Id)

    $sql = @"
SELECT row_to_json(t)
FROM (
    SELECT id, name, nodes, connections, settings
    FROM workflow_entity
    WHERE id = '$Id'
) t;
"@

    $json = Invoke-PsqlScalar $sql
    if (-not $json) { throw "Workflow '$Id' not found." }
    return ($json | ConvertFrom-Json)
}

function Test-Edge {
    param(
        $Connections,
        [string]$Source,
        [string]$Target
    )

    $sourceProp = $Connections.PSObject.Properties[$Source]
    if (-not $sourceProp) { return $false }

    $mainProp = $sourceProp.Value.PSObject.Properties["main"]
    if (-not $mainProp) { return $false }

    foreach ($group in @($mainProp.Value)) {
        foreach ($edge in @($group)) {
            if ($edge.node -eq $Target) { return $true }
        }
    }

    return $false
}

$current = Get-WorkflowRow -Id $WorkflowId
$patch   = Read-JsonFile -Path $PatchFile

$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$backupDir = ".\workflow_backups"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

$beforeFile = Join-Path $backupDir "$WorkflowId.$ts.before.json"
$previewFile = Join-Path $backupDir "$WorkflowId.$ts.preview.json"

Write-JsonFile -Path $beforeFile -Object $current
Msg " OK " "Backup saved: $beforeFile" "Green"

if ($patch.renameTo) {
    $current.name = $patch.renameTo
}

Write-JsonFile -Path $previewFile -Object $current
Msg " OK " "Preview saved: $previewFile" "Green"

$errors = @()

foreach ($nodeName in @($patch.requiredNodes)) {
    $exists = @($current.nodes | Where-Object { $_.name -eq $nodeName }).Count -gt 0
    if (-not $exists) {
        $errors += "Required node missing: $nodeName"
    }
}

foreach ($nodeName in @($patch.forbiddenNodes)) {
    $exists = @($current.nodes | Where-Object { $_.name -eq $nodeName }).Count -gt 0
    if ($exists) {
        $errors += "Forbidden node present: $nodeName"
    }
}

foreach ($edge in @($patch.requiredEdges)) {
    if (-not (Test-Edge -Connections $current.connections -Source $edge.source -Target $edge.target)) {
        $errors += "Required edge missing: $($edge.source) -> $($edge.target)"
    }
}

foreach ($edge in @($patch.forbiddenEdges)) {
    if (Test-Edge -Connections $current.connections -Source $edge.source -Target $edge.target) {
        $errors += "Forbidden edge present: $($edge.source) -> $($edge.target)"
    }
}

if ($errors.Count -gt 0) {
    Msg "FAIL" "Validation failed before deploy:" "Red"
    $errors | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }
    exit 1
}

if ($DryRun) {
    Msg " OK " "Dry run passed. No database changes applied." "Green"
    exit 0
}

$nameJson = ($current.name | ConvertTo-Json -Compress).Replace("'", "''")
$nodesJson = ($current.nodes | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")
$connJson = ($current.connections | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")
$settingsJson = ($current.settings | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")

$sql = @"
UPDATE workflow_entity
SET
  name = $nameJson,
  nodes = '$nodesJson'::json,
  connections = '$connJson'::json,
  settings = '$settingsJson'::json,
  "updatedAt" = NOW()
WHERE id = '$WorkflowId';
"@

Invoke-Psql $sql | Out-Null
Msg " OK " "Deploy successful" "Green"