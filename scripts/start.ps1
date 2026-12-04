<#
.SYNOPSIS
    One-command startup script for MemoryMesh (FastAPI backend + Vite React frontend).
    Preserves all stored Neo4j and ChromaDB data and bypasses system HTTP proxies on loopback.
#>
[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173,
    [int]$TimeoutSeconds = 90
)

$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RootDir

function Invoke-LoopbackGet {
    param([string]$Url, [int]$RequestTimeoutSec = 4)
    Add-Type -AssemblyName System.Net.Http
    $handler = New-Object System.Net.Http.HttpClientHandler
    $handler.UseProxy = $false
    $client = New-Object System.Net.Http.HttpClient($handler)
    $client.Timeout = [TimeSpan]::FromSeconds($RequestTimeoutSec)
    try {
        $resp = $client.GetAsync($Url).GetAwaiter().GetResult()
        $body = $resp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        return [PSCustomObject]@{
            StatusCode = [int]$resp.StatusCode
            Body       = $body
        }
    } finally {
        $client.Dispose()
        $handler.Dispose()
    }
}

$venvPython = Join-Path $RootDir "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "Backend virtualenv missing at $venvPython. Run .\scripts\setup.ps1 first."
}

$viteEntry = Join-Path $RootDir "frontend\node_modules\vite\bin\vite.js"
if (-not (Test-Path $viteEntry)) {
    throw "Frontend dependencies missing ($viteEntry). Run .\scripts\setup.ps1 first."
}

$pidFile = Join-Path $RootDir ".memorymesh_pids.json"
if (Test-Path $pidFile) {
    try {
        $existing = Get-Content $pidFile -Raw | ConvertFrom-Json
        $bAlive = $existing.backend_pid -and (Get-Process -Id $existing.backend_pid -ErrorAction SilentlyContinue)
        $fAlive = $existing.frontend_pid -and (Get-Process -Id $existing.frontend_pid -ErrorAction SilentlyContinue)
        if ($bAlive -and $fAlive) {
            Write-Host "MemoryMesh is already running (Backend PID $($existing.backend_pid), Frontend PID $($existing.frontend_pid))." -ForegroundColor Yellow
            Write-Host "Frontend URL : http://localhost:$($existing.frontend_port)"
            Write-Host "Backend URL  : http://127.0.0.1:$($existing.backend_port)"
            Write-Host "Stop cleanly : .\scripts\stop.ps1"
            exit 0
        }
    } catch {
        Remove-Item -Force $pidFile -ErrorAction SilentlyContinue
    }
}

$runtimeDir = Join-Path $RootDir ".memorymesh_runtime"
New-Item -ItemType Directory -Force -Path $runtimeDir | Out-Null

$env:NO_PROXY = "127.0.0.1,localhost"
$env:no_proxy = "127.0.0.1,localhost"
$env:VITE_API_BASE_URL = "http://127.0.0.1:$BackendPort"

$backendOutLog = Join-Path $runtimeDir "backend_stdout.log"
$backendErrLog = Join-Path $runtimeDir "backend_stderr.log"
$frontendOutLog = Join-Path $runtimeDir "frontend_stdout.log"
$frontendErrLog = Join-Path $runtimeDir "frontend_stderr.log"

Write-Host "Starting MemoryMesh FastAPI backend on http://127.0.0.1:$BackendPort ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $venvPython `
    -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory $RootDir `
    -RedirectStandardOutput $backendOutLog `
    -RedirectStandardError $backendErrLog `
    -WindowStyle Hidden `
    -PassThru

Write-Host "Starting MemoryMesh Vite frontend on http://localhost:$FrontendPort ..." -ForegroundColor Cyan
$frontendProc = Start-Process -FilePath "node" `
    -ArgumentList $viteEntry, "--host", "localhost", "--port", "$FrontendPort", "--strictPort" `
    -WorkingDirectory (Join-Path $RootDir "frontend") `
    -RedirectStandardOutput $frontendOutLog `
    -RedirectStandardError $frontendErrLog `
    -WindowStyle Hidden `
    -PassThru

$pidRecord = [ordered]@{
    root          = $RootDir
    started_at    = (Get-Date).ToUniversalTime().ToString("o")
    backend_pid   = $backendProc.Id
    frontend_pid  = $frontendProc.Id
    backend_port  = $BackendPort
    frontend_port = $FrontendPort
}
$pidRecord | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$backendReady = $false
$frontendReady = $false

Write-Host "Waiting for backend /api/health and frontend readiness (timeout ${TimeoutSeconds}s)..."
while ((Get-Date) -lt $deadline) {
    if (-not $backendReady) {
        if ($backendProc.HasExited) {
            Write-Host "Backend exited prematurely. Log tail:" -ForegroundColor Red
            Get-Content $backendErrLog -Tail 30 -ErrorAction SilentlyContinue
            throw "Backend process exited with code $($backendProc.ExitCode)."
        }
        try {
            $res = Invoke-LoopbackGet -Url "http://127.0.0.1:$BackendPort/api/health"
            if ($res.StatusCode -eq 200) { $backendReady = $true }
        } catch {}
    }

    if (-not $frontendReady) {
        if ($frontendProc.HasExited) {
            Write-Host "Frontend exited prematurely. Log tail:" -ForegroundColor Red
            Get-Content $frontendErrLog -Tail 30 -ErrorAction SilentlyContinue
            throw "Frontend process exited with code $($frontendProc.ExitCode)."
        }
        try {
            $fres = Invoke-LoopbackGet -Url "http://localhost:$FrontendPort"
            if ($fres.StatusCode -lt 500) { $frontendReady = $true }
        } catch {}
    }

    if ($backendReady -and $frontendReady) { break }
    Start-Sleep -Milliseconds 600
}

if (-not ($backendReady -and $frontendReady)) {
    & (Join-Path $PSScriptRoot "stop.ps1") | Out-Null
    throw "Timed out waiting for MemoryMesh services (backendReady=$backendReady, frontendReady=$frontendReady)."
}

Write-Host ""
Write-Host "=== MemoryMesh Ready ===" -ForegroundColor Green
Write-Host "  Application UI   : http://localhost:$FrontendPort"
Write-Host "  Live Demo Lab    : http://localhost:$FrontendPort/demo"
Write-Host "  Evaluation Suite : http://localhost:$FrontendPort/evaluation"
Write-Host "  API Swagger Docs : http://127.0.0.1:$BackendPort/docs"
Write-Host "  Backend PID      : $($backendProc.Id)"
Write-Host "  Frontend PID     : $($frontendProc.Id)"
Write-Host "  Health Check     : .\scripts\health-check.ps1"
Write-Host "  Shutdown         : .\scripts\stop.ps1"
