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
$vite = Join-Path $frontendDirectory "node_modules\vite\bin\vite.js"
if (-not (Get-Command node.exe -ErrorAction SilentlyContinue) -or -not (Test-Path -LiteralPath $vite)) {
    throw "Install Node.js 24 and run npm.cmd ci --prefix frontend first."
}
if ($BackendPort -eq $FrontendPort) {
    throw "BackendPort and FrontendPort must be different."
}
foreach ($port in @($BackendPort, $FrontendPort)) {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $port)
    try {
        $listener.Start()
    } catch {
        throw "Port $port is unavailable. Choose another port with -BackendPort or -FrontendPort."
    } finally {
        $listener.Stop()
    }
}

$previousTarget = $env:HIRELENS_API_TARGET
$backend = Start-Job -ArgumentList $backendDirectory, $pythonPath, $BackendPort -ScriptBlock {
    param($directory, $python, $port)
    Set-Location -LiteralPath $directory
    & $python -m uvicorn main:app --host 127.0.0.1 --port $port --log-level warning 2>&1
}
try {
    $env:HIRELENS_API_TARGET = "http://127.0.0.1:$BackendPort"
    Write-Output "Starting HireLens API..."
    $deadline = (Get-Date).AddSeconds(45)
    while ($true) {
        if ($backend.State -ne "Running" -or (Get-Date) -gt $deadline) {
            Receive-Job $backend -ErrorAction Continue
            throw "The backend could not start. Check the Python dependencies and port $BackendPort."
        }
        try {
            $health = Invoke-RestMethod "$env:HIRELENS_API_TARGET/api/health" -TimeoutSec 2
            if ($health.status -eq "ok" -and $health.service -eq "HireLens API") { break }
        } catch {
            Start-Sleep -Milliseconds 350
        }
    }
    Write-Output "API ready. Press Ctrl+C to stop both services."
    Push-Location -LiteralPath $frontendDirectory
    try {
        & node.exe $vite --host 127.0.0.1 --port $FrontendPort --strictPort
        if ($LASTEXITCODE -ne 0) { throw "Vite exited with code $LASTEXITCODE." }
    } finally {
        Pop-Location
    }
} finally {
    $env:HIRELENS_API_TARGET = $previousTarget
    Stop-Job $backend
    Remove-Job $backend
}
