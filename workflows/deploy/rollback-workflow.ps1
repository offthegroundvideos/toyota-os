param(
    [Parameter(Mandatory=$true)]
    [string]$BackupFile,

    [string]$DbUser = "toyota_user",
    [string]$DbName = "toyota_os",
    [string]$PgContainer = "toyota_postgres"
)

$ErrorActionPreference = "Stop"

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

$workflow = Get-Content $BackupFile -Raw | ConvertFrom-Json

$nameEscaped = ([string]$workflow.name).Replace("'", "''")
$nodesJson = ($workflow.nodes | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")
$connJson = ($workflow.connections | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")
$settingsJson = ($workflow.settings | ConvertTo-Json -Depth 100 -Compress).Replace("'", "''")

$sql = @"
UPDATE workflow_entity
SET
  name = '$nameEscaped',
  nodes = '$nodesJson'::json,
  connections = '$connJson'::json,
  settings = '$settingsJson'::json,
  "updatedAt" = NOW()
WHERE id = '$($workflow.id)';
"@

Invoke-Psql -Sql $sql -PgContainer $PgContainer -DbUser $DbUser -DbName $DbName | Out-Null
Write-Host "[ OK ] Rollback applied: $($workflow.id) -> $($workflow.name)" -ForegroundColor Green
