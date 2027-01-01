# Starts the page of CROSSROADS on this computer, and opens the browser. This window must stay open.
$python = Get-Command python, python3, py -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $python) { Write-Host 'Python was not found. Install Python 3.11 or newer from https://www.python.org'; exit 3 }
& $python.Source (Join-Path $PSScriptRoot 'crossroads.py') page @args
exit $LASTEXITCODE
