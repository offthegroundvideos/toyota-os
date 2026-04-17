param(
    [Parameter(Mandatory=$true)]
    [string]$WorkflowId,

    [Parameter(Mandatory=$true)]
    [string]$PatchFile,

    [string]$DbUser = "toyota_user",
    [string]$DbName = "toyota_os",
    [string]$PgContainer = "toyota_postgres"
)

$ErrorActionPreference = "Stop"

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
    return ($json | ConvertFrom-Json)
}

$current = Get-WorkflowRow -Id $WorkflowId -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName
$patch = Get-Content $PatchFile -Raw | ConvertFrom-Json

$currentNames = @($current.nodes | ForEach-Object { $_.name })
$requiredNames = @($patch.requiredNodes)
$forbiddenNames = @($patch.forbiddenNodes)

Write-Host "=== WORKFLOW ===" -ForegroundColor Cyan
Write-Host $current.name

Write-Host "`n=== REQUIRED NODES STATUS ===" -ForegroundColor Cyan
foreach ($n in $requiredNames) {
    $exists = @($current.nodes | Where-Object { $_.name -eq $n }).Count -gt 0
    Write-Host ("{0} : {1}" -f $n, ($(if ($exists) { "present" } else { "missing" })))
}

Write-Host "`n=== FORBIDDEN NODES STATUS ===" -ForegroundColor Cyan
foreach ($n in $forbiddenNames) {
    $exists = @($current.nodes | Where-Object { $_.name -eq $n }).Count -gt 0
    Write-Host ("{0} : {1}" -f $n, ($(if ($exists) { "present" } else { "not present" })))
}

Write-Host "`n=== PATCH OPS ===" -ForegroundColor Cyan
foreach ($op in @($patch.nodeOps)) {
    Write-Host ("nodeOp: {0}" -f ($op | ConvertTo-Json -Compress))
}
foreach ($op in @($patch.connectionOps)) {
    Write-Host ("connectionOp: {0}" -f ($op | ConvertTo-Json -Compress))
}
