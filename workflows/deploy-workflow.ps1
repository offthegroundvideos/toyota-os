param(
    [Parameter(Mandatory=$true)]
    [string]$WorkflowId,

    [Parameter(Mandatory=$true)]
    [string]$Patch
)

$ErrorActionPreference = "Stop"

Write-Host "=== Toyota OS Deploy Script ===" -ForegroundColor Cyan

# -----------------------------
# 1. Backup current workflow
# -----------------------------
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backupFile = ".\backup_${WorkflowId}_$timestamp.json"

Write-Host "Backing up current workflow..."
docker exec -i toyota_postgres psql -U toyota_user -d toyota_os -t -A -c "
SELECT row_to_json(t)
FROM (
    SELECT id, name, nodes, connections
    FROM workflow_entity
    WHERE id = '$WorkflowId'
) t;
" > $backupFile

Write-Host "Backup saved to $backupFile"

# -----------------------------
# 2. Load patch
# -----------------------------
Write-Host "Loading patch file..."
$patchJson = Get-Content $Patch -Raw

# Escape JSON for SQL
$escaped = $patchJson.Replace("'", "''")

# -----------------------------
# 3. Apply patch (connections only for now)
# -----------------------------
Write-Host "Applying patch..."

docker exec -i toyota_postgres psql -U toyota_user -d toyota_os -c "
UPDATE workflow_entity
SET connections = '$escaped'::jsonb,
    \"updatedAt\" = NOW()
WHERE id = '$WorkflowId';
"

# -----------------------------
# 4. Validate patch
# -----------------------------
Write-Host "Validating patch..."

$result = docker exec -i toyota_postgres psql -U toyota_user -d toyota_os -t -A -c "
SELECT
  (connections::text LIKE '%Queue Planner Draft%'),
  (connections::text LIKE '%Extract Planner Draft%Queue Planner Draft%'),
  (connections::text LIKE '%Queue Planner Draft%Log Planner Queue Creation%')
FROM workflow_entity
WHERE id = '$WorkflowId';
"

if ($result -notmatch "t\|t\|t") {
    Write-Host "❌ Validation failed. Rolling back..." -ForegroundColor Red

    $backupJson = Get-Content $backupFile -Raw
    $backupEscaped = $backupJson.Replace("'", "''")

    docker exec -i toyota_postgres psql -U toyota_user -d toyota_os -c "
    UPDATE workflow_entity
    SET connections = ($backupEscaped::json->>'connections')::jsonb
    WHERE id = '$WorkflowId';
    "

    Write-Host "Rollback complete." -ForegroundColor Yellow
    exit 1
}

Write-Host "✅ Deploy successful." -ForegroundColor Green