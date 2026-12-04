<#
.SYNOPSIS
    Stops ONLY the FastAPI and Vite processes launched by MemoryMesh scripts/start.ps1.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pidFile = Join-Path $RootDir ".memorymesh_pids.json"

if (-not (Test-Path $pidFile)) {
    Write-Host "No active MemoryMesh PID file found ($pidFile). Nothing stopped." -ForegroundColor Yellow
    exit 0
}

$record = Get-Content $pidFile -Raw | ConvertFrom-Json
if ($record.root -and ((Resolve-Path $record.root -ErrorAction SilentlyContinue).Path -ne $RootDir)) {
    throw "Refusing stop: PID file root '$($record.root)' does not match '$RootDir'."
}

function Stop-VerifiedWorkspaceProcess {
    param([int]$TargetPid, [string]$ExpectedPattern, [string]$Label)
    if ($TargetPid -le 0) { return }
    $proc = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
    if (-not $proc) {
        Write-Host "$Label (PID $TargetPid) is already stopped."
        return
    }
    $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $TargetPid" -ErrorAction SilentlyContinue
    $cmd = if ($cim) { [string]$cim.CommandLine } else { "" }
    if ($cmd -and ($cmd -notmatch $ExpectedPattern)) {
        Write-Warning "Skipping PID $TargetPid for $Label because its command line does not match '$ExpectedPattern'."
        return
    }
    # Stop child processes spawned by uvicorn/vite first, then target PID
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $TargetPid" -ErrorAction SilentlyContinue
    foreach ($child in $children) {
        Stop-Process -Id $child.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Stop-Process -Id $TargetPid -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped $Label (PID $TargetPid)." -ForegroundColor Green
}

Stop-VerifiedWorkspaceProcess -TargetPid ([int]$record.frontend_pid) -ExpectedPattern "vite" -Label "MemoryMesh Vite Frontend"
Stop-VerifiedWorkspaceProcess -TargetPid ([int]$record.backend_pid) -ExpectedPattern "uvicorn.*backend\.main" -Label "MemoryMesh FastAPI Backend"

Remove-Item -Force $pidFile -ErrorAction SilentlyContinue
Write-Host "MemoryMesh stopped cleanly." -ForegroundColor Cyan
