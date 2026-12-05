# Start the gateway, the three games and the Nuxt dev server (Windows). Close the window to stop.
Set-Location (Join-Path $PSScriptRoot "..")
$env:PYTHONPATH = (Get-Location).Path
$ports = @{ gateway = 8300; mystery = 8301; kitchen = 8302; quiz = 8303 }
$procs = @()
foreach ($svc in $ports.Keys) {
  $env:SERVICE_NAME = $svc
  $procs += Start-Process -PassThru -NoNewWindow -WorkingDirectory $svc -FilePath "$svc/.venv/Scripts/python.exe" `
    -ArgumentList "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", $ports[$svc], "--no-proxy-headers"
}
$env:NUXT_GATEWAY_URL = "http://127.0.0.1:8300"
try { Push-Location web; npm run dev } finally { Pop-Location; $procs | Stop-Process -ErrorAction SilentlyContinue }
