param(
    [Parameter(Mandatory=$true)]
    [string]$ManifestFile,

    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$manifest = Get-Content $ManifestFile -Raw | ConvertFrom-Json

foreach ($item in @($manifest.workflows)) {
    Write-Host ""
    Write-Host ("=== DEPLOYING {0} ({1}) ===" -f $item.name, $item.workflowId) -ForegroundColor Magenta

    $args = @(
        ".\deploy\deploy-workflow-v3.ps1",
        "-WorkflowId", $item.workflowId,
        "-PatchFile", $item.patchFile
    )

    if ($DryRun) {
        $args += "-DryRun"
    }

    & powershell -ExecutionPolicy Bypass -File $args[0] $args[1] $args[2] $args[3] $args[4] $(if ($DryRun) { $args[5] })
    if ($LASTEXITCODE -ne 0) {
        throw "Deploy failed for workflow $($item.name)"
    }
}
