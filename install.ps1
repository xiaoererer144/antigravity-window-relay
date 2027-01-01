# Install Window Relay plugin into Antigravity (Windows PowerShell)
$ErrorActionPreference = "Stop"
$src = $PSScriptRoot
$dst = Join-Path $env:USERPROFILE ".gemini\config\plugins\window-relay"

New-Item -ItemType Directory -Path $dst -Force | Out-Null

$items = @("plugin.json", "README.md", "LICENSE", "assets", "rules", "skills")
foreach ($item in $items) {
    $from = Join-Path $src $item
    if (Test-Path $from) {
        Copy-Item -Path $from -Destination $dst -Recurse -Force
    }
}

Write-Host "[OK] Window Relay installed to: $dst" -ForegroundColor Green
Write-Host "You can now use it directly in Antigravity (refresh/restart UI if needed to view it in Plugins)."
