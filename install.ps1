# Install Window Relay v2.0.0 plugin into Antigravity (Windows PowerShell)
$ErrorActionPreference = "Stop"
$src = $PSScriptRoot
$dst = Join-Path $env:USERPROFILE ".gemini\config\plugins\window-relay"

New-Item -ItemType Directory -Path $dst -Force | Out-Null

$items = @("plugin.json", "hooks.json", "mcp_config.json", "README.md", "LICENSE", "assets", "mcp", "rules", "skills")
foreach ($item in $items) {
    $from = Join-Path $src $item
    if (Test-Path $from) {
        Copy-Item -Path $from -Destination $dst -Recurse -Force
    }
}

Write-Host "[OK] Window Relay v2.0.0 installed to: $dst" -ForegroundColor Green
Write-Host "Open 'Window Relay' from Antigravity's left sidebar or side-pane '+' menu (refresh/restart UI if needed)."
