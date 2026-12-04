<#
.SYNOPSIS
    First-time setup helper for MemoryMesh on Windows.
    Never overwrites existing credentials in backend/.env or frontend/.env
    and preserves any existing ChromaDB or Neo4j data.
#>
[CmdletBinding()]
param(
    [switch]$SkipInstall,
    [switch]$BuildFrontend
)

$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RootDir

Write-Host "=== MemoryMesh Environment Setup ===" -ForegroundColor Cyan
Write-Host "Workspace: $RootDir"

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    throw "Python 3.11+ was not found on PATH."
}
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
$npmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $nodeCmd -or -not $npmCmd) {
    throw "Node.js and npm.cmd are required on PATH."
}

$venvDir = Join-Path $RootDir "backend\.venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating Python virtual environment at backend\.venv ..."
    & python -m venv $venvDir
}

if (-not $SkipInstall) {
    Write-Host "Installing / verifying backend Python dependencies ..."
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install -r (Join-Path $RootDir "backend\requirements.txt")
}

$backendEnv = Join-Path $RootDir "backend\.env"
$backendEnvExample = Join-Path $RootDir "backend\.env.example"
if (-not (Test-Path $backendEnv)) {
    Copy-Item $backendEnvExample $backendEnv
    Write-Host "Created backend\.env from template. Add GEMINI_API_KEY and NEO4J_* credentials before live cloud runs." -ForegroundColor Yellow
} else {
    Write-Host "Preserving existing backend\.env (never overwriting credentials)." -ForegroundColor Green
}

$frontendEnv = Join-Path $RootDir "frontend\.env"
$frontendEnvExample = Join-Path $RootDir "frontend\.env.example"
if (-not (Test-Path $frontendEnv)) {
    Copy-Item $frontendEnvExample $frontendEnv
    Write-Host "Created frontend\.env from template." -ForegroundColor Yellow
} else {
    Write-Host "Preserving existing frontend\.env." -ForegroundColor Green
}

$chromaDir = Join-Path $RootDir "backend\storage\chroma"
New-Item -ItemType Directory -Force -Path $chromaDir | Out-Null

$frontendNodeModules = Join-Path $RootDir "frontend\node_modules"
if (-not $SkipInstall -or -not (Test-Path $frontendNodeModules)) {
    Write-Host "Installing / verifying frontend npm packages ..."
    & npm.cmd --prefix (Join-Path $RootDir "frontend") install
}

if ($BuildFrontend) {
    Write-Host "Building frontend production bundle ..."
    & npm.cmd --prefix (Join-Path $RootDir "frontend") run build
}

Write-Host "Setup complete. Start MemoryMesh with: .\scripts\start.ps1" -ForegroundColor Green
