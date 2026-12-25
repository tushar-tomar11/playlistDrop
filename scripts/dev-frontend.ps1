$ErrorActionPreference = "Stop"
Set-Location (Join-Path (Split-Path -Parent $PSScriptRoot) "frontend")
if (-not (Test-Path node_modules)) {
  npm install
}
npx next dev -H 127.0.0.1 -p 3000
