param(
    [ValidateRange(1, 65535)]
    [int]$BackendPort = 8001,
    [ValidateRange(1, 65535)]
    [int]$FrontendPort = 5175
)

$ErrorActionPreference = "Stop"

$backendDirectory = Join-Path $PSScriptRoot "backend"
$frontendDirectory = Join-Path $PSScriptRoot "frontend"
$pythonPath = Join-Path $backendDirectory ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
    throw "Backend virtual environment not found. Create it using the Windows setup instructions in README.md."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "npm was not found. Install the Node.js version documented in README.md."
}
if ($BackendPort -eq $FrontendPort) {
    throw "BackendPort and FrontendPort must be different."
}

foreach ($port in @($BackendPort, $FrontendPort)) {
    $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        throw "Port $port is already in use. Stop that service or choose another port with start.ps1 parameters."
    }
}

$env:HIRELENS_API_TARGET = "http://127.0.0.1:$BackendPort"
$backendCommand = "& `"$pythonPath`" -m uvicorn main:app --reload --host 127.0.0.1 --port $BackendPort"
$frontendCommand = "npm run dev -- --host 127.0.0.1 --port $FrontendPort"

Start-Process powershell.exe `
    -WorkingDirectory $backendDirectory `
    -ArgumentList @("-NoExit", "-Command", $backendCommand)
Start-Process powershell.exe `
    -WorkingDirectory $frontendDirectory `
    -ArgumentList @("-NoExit", "-Command", $frontendCommand)

Write-Output "Backend:  http://127.0.0.1:$BackendPort"
Write-Output "Frontend: http://127.0.0.1:$FrontendPort"
