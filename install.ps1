$ErrorActionPreference = "Stop"

$SourceDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PluginsRoot = Join-Path $env:USERPROFILE ".gemini\config\plugins"
$TargetDir = Join-Path $PluginsRoot "ai-video-studio"

if (-not (Test-Path (Join-Path $SourceDir "plugin.json"))) {
    throw "plugin.json not found in $SourceDir. Run install.ps1 from inside the ai-video-studio folder."
}

New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null

# Copy plugin assets cleanly (excluding transient cache/git dirs)
$items = Get-ChildItem -Path $SourceDir -Force | Where-Object {
    $_.Name -notin @(".git", "__pycache__", ".pytest_cache", ".venv")
}
foreach ($item in $items) {
    $dest = Join-Path $TargetDir $item.Name
    if (Test-Path $dest) {
        Remove-Item -Recurse -Force $dest
    }
    Copy-Item -Recurse -Force $item.FullName $dest
}

Write-Host ""
Write-Host "AI Video Studio installed to: $TargetDir" -ForegroundColor Green
Write-Host "Restart or reload Antigravity Customizations if already open, then try:" -ForegroundColor Cyan
Write-Host '  "Make a 30-second vertical Reel explaining <my idea> using my voice"' -ForegroundColor White
Write-Host ""
