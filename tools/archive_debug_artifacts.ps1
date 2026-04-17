param(
    [string]$Root = "C:\toyota-os"
)

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$archiveRoot = Join-Path $Root ("archive\debug_" + $timestamp)
$patterns = @(
    "temp_*",
    "exec*.txt",
    "latest_intake_*.txt",
    "intake_nodes_*.txt"
)

New-Item -ItemType Directory -Path $archiveRoot -Force | Out-Null

$moved = @()
foreach ($pattern in $patterns) {
    Get-ChildItem -Path $Root -Filter $pattern -File -ErrorAction SilentlyContinue | ForEach-Object {
        $destination = Join-Path $archiveRoot $_.Name
        Move-Item -LiteralPath $_.FullName -Destination $destination -Force
        $moved += $destination
    }
}

Write-Output "Archive root: $archiveRoot"
if ($moved.Count -eq 0) {
    Write-Output "No matching debug artifacts were moved."
} else {
    Write-Output "Moved files:"
    $moved | ForEach-Object { Write-Output $_ }
}
