<#
.SYNOPSIS
    Starts MemoryMesh if needed, opens an isolated Live Demo Lab session, and optionally executes all 8 guided steps.
#>
[CmdletBinding()]
param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173,
    [switch]$RunWalkthrough
)

$ErrorActionPreference = "Stop"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RootDir

function Invoke-LoopbackRequest {
    param(
        [string]$Method = "GET",
        [string]$Url,
        [string]$JsonBody = "",
        [int]$TimeoutSec = 45
    )
    Add-Type -AssemblyName System.Net.Http
    $handler = New-Object System.Net.Http.HttpClientHandler
    $handler.UseProxy = $false
    $client = New-Object System.Net.Http.HttpClient($handler)
    $client.Timeout = [TimeSpan]::FromSeconds($TimeoutSec)
    try {
        if ($Method -eq "POST") {
            $content = New-Object System.Net.Http.StringContent($JsonBody, [System.Text.Encoding]::UTF8, "application/json")
            $resp = $client.PostAsync($Url, $content).GetAwaiter().GetResult()
        } else {
            $resp = $client.GetAsync($Url).GetAwaiter().GetResult()
        }
        $body = $resp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        return [PSCustomObject]@{ StatusCode = [int]$resp.StatusCode; Body = $body }
    } finally {
        $client.Dispose()
        $handler.Dispose()
    }
}

$needStart = $false
try {
    $probe = Invoke-LoopbackRequest -Method "GET" -Url "http://127.0.0.1:$BackendPort/api/health" -TimeoutSec 3
    if ($probe.StatusCode -ne 200) { $needStart = $true }
} catch {
    $needStart = $true
}

if ($needStart) {
    & (Join-Path $PSScriptRoot "start.ps1") -BackendPort $BackendPort -FrontendPort $FrontendPort
}

$sessRes = Invoke-LoopbackRequest -Method "POST" -Url "http://127.0.0.1:$BackendPort/api/demo/sessions" -JsonBody '{"label":"Phase 8 One-Command Demo"}'
if ($sessRes.StatusCode -ne 200 -and $sessRes.StatusCode -ne 201) {
    throw "Failed to create demo session: HTTP $($sessRes.StatusCode) $($sessRes.Body)"
}
$sess = $sessRes.Body | ConvertFrom-Json
$sid = $sess.session_id

Write-Host ""
Write-Host "=== MemoryMesh Isolated Live Demo Ready ===" -ForegroundColor Green
Write-Host "  Session ID : $sid"
Write-Host "  Demo UI    : http://localhost:$FrontendPort/demo"

if ($RunWalkthrough) {
    Write-Host "Executing 8-step isolated demo verification ..." -ForegroundColor Cyan
    foreach ($step in $sess.guided_steps) {
        if ($step.step_type -eq "ingest") {
            $anBody = @{
                text            = $step.statement_or_question
                source_id       = $step.recommended_source_id
                effective_date  = $step.effective_date
                context         = $step.context
                step_number     = $step.step_number
                expected_action = $step.expected_label
            } | ConvertTo-Json -Depth 6 -Compress
            $anRes = Invoke-LoopbackRequest -Method "POST" -Url "http://127.0.0.1:$BackendPort/api/demo/sessions/$sid/analyze" -JsonBody $anBody -TimeoutSec 60
            if ($anRes.StatusCode -ne 200) { throw "Step $($step.step_number) analyze failed: $($anRes.Body)" }
            $an = $anRes.Body | ConvertFrom-Json

            $confirmedFacts = @()
            foreach ($fa in $an.preview.fact_analyses) {
                $f = $fa.fact
                $d = $fa.decision
                $recAction = if ($d -and $d.recommended_action) { $d.recommended_action } else { "ADD" }
                $factStatus = if ($recAction -eq "DISPUTE") { "disputed" } else { "pending_review" }
                $confirmedFacts += @{
                    fact_id             = $f.fact_id
                    entity_id           = if ($fa.entity_resolution) { $fa.entity_resolution.entity_id } else { $null }
                    entity              = $f.entity
                    entity_type         = $f.entity_type
                    property            = $f.property
                    value               = $f.value
                    data_type           = $f.data_type
                    previous_value      = $f.previous_value
                    context             = $f.context
                    event_time          = $f.event_time
                    valid_from          = $f.valid_from
                    valid_until         = $f.valid_until
                    temporal_expression = $f.temporal_expression
                    temporal_precision  = $f.temporal_precision
                    assertion_type      = $f.assertion_type
                    raw_text            = $f.raw_text
                    status              = $factStatus
                    decision_id         = if ($d) { $d.decision_id } else { $null }
                    selected_action     = $recAction
                    apply_decision      = $true
                    confirm_replace     = ($recAction -eq "REPLACE")
                    decision_reason     = "Phase 8 demo walkthrough step $($step.step_number)"
                    actor               = "demo_user"
                }
            }

            $cfBody = @{
                analysis_id     = $an.preview.analysis_id
                idempotency_key = "demo-step-$($step.step_number)-$([guid]::NewGuid().ToString('N').Substring(0,8))"
                source_id       = $step.recommended_source_id
                facts           = $confirmedFacts
                relationships   = @($an.preview.extracted_relationships)
                step_number     = $step.step_number
                expected_action = $step.expected_label
            } | ConvertTo-Json -Depth 8 -Compress
            $cfRes = Invoke-LoopbackRequest -Method "POST" -Url "http://127.0.0.1:$BackendPort/api/demo/sessions/$sid/confirm" -JsonBody $cfBody -TimeoutSec 30
            if ($cfRes.StatusCode -ne 200) { throw "Step $($step.step_number) confirm failed: $($cfRes.Body)" }
            $cf = $cfRes.Body | ConvertFrom-Json
            $applied = ($cf.actual_actions -join ", ")
            Write-Host ("  Step {0} ({1}) -> Applied: {2} (expected: {3})" -f $step.step_number, $step.title, $applied, $step.expected_label) -ForegroundColor Green
        } else {
            $qBody = @{
                question        = $step.statement_or_question
                step_number     = $step.step_number
                expected_answer = $step.expected_label
            } | ConvertTo-Json -Depth 4 -Compress
            $askRes = Invoke-LoopbackRequest -Method "POST" -Url "http://127.0.0.1:$BackendPort/api/demo/sessions/$sid/ask" -JsonBody $qBody -TimeoutSec 60
            if ($askRes.StatusCode -ne 200) { throw "Step $($step.step_number) ask failed: $($askRes.Body)" }
            $ans = $askRes.Body | ConvertFrom-Json
            Write-Host ("  Step {0} ({1}) -> Mode: {2} | Answer: {3}" -f $step.step_number, $step.title, $ans.answer_response.answer_mode, $ans.answer_response.answer) -ForegroundColor Green
        }
    }
}
