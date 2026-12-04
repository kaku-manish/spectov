<#
.SYNOPSIS
    Queries MemoryMesh backend health, live dependency diagnostics, evaluation readiness, and frontend reachability.
#>
[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"

function Invoke-LoopbackJson {
    param([string]$Url, [int]$TimeoutSec = 10)
    Add-Type -AssemblyName System.Net.Http
    $handler = New-Object System.Net.Http.HttpClientHandler
    $handler.UseProxy = $false
    $client = New-Object System.Net.Http.HttpClient($handler)
    $client.Timeout = [TimeSpan]::FromSeconds($TimeoutSec)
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

Write-Host "=== MemoryMesh Health Check ===" -ForegroundColor Cyan

$healthRes = Invoke-LoopbackJson -Url "http://127.0.0.1:$BackendPort/api/health"
if ($healthRes.StatusCode -ne 200) {
    throw "Backend /api/health returned HTTP $($healthRes.StatusCode)"
}
$health = $healthRes.Body | ConvertFrom-Json
Write-Host ("Backend     : OK ({0} v{1} - {2})" -f $health.status, $health.version, $health.phase) -ForegroundColor Green

$statusRes = Invoke-LoopbackJson -Url "http://127.0.0.1:$BackendPort/api/status" -TimeoutSec 20
$sys = $statusRes.Body | ConvertFrom-Json
foreach ($svcProp in @("backend", "gemini", "neo4j", "chromadb")) {
    $svc = $sys.services.$svcProp
    if ($null -ne $svc) {
        $color = if ($svc.available) { "Green" } else { "Yellow" }
        Write-Host ("{0,-11} : {1} - {2}" -f $svcProp, $svc.status, $svc.message) -ForegroundColor $color
    }
}
if ($null -ne $sys.embeddings) {
    $color = if ($sys.embeddings.available) { "Green" } else { "Yellow" }
    Write-Host ("{0,-11} : {1} - {2}" -f "embeddings", $sys.embeddings.status, $sys.embeddings.message) -ForegroundColor $color
}

$evalRes = Invoke-LoopbackJson -Url "http://127.0.0.1:$BackendPort/api/evaluation/latest"
$eval = $evalRes.Body | ConvertFrom-Json
$evalPhase = if ($eval.phase7 -and $eval.phase7.phase) { $eval.phase7.phase } elseif ($eval.phase5) { "phase5" } else { "unknown" }
Write-Host ("Evaluation  : {0} (Suite: {1})" -f $eval.status, $evalPhase) -ForegroundColor Cyan

$frontRes = Invoke-LoopbackJson -Url "http://localhost:$FrontendPort"
if ($frontRes.StatusCode -ge 500) {
    throw "Frontend returned HTTP $($frontRes.StatusCode)"
}
Write-Host "Frontend    : OK (HTTP $($frontRes.StatusCode) at http://localhost:$FrontendPort)" -ForegroundColor Green
