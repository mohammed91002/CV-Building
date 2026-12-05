#Requires -Version 5.1
# CV Building Loop — Claude (review) → Agy (create) → Codex (polish)
# Every 5 minutes, checks if tasks are done.

# ─── CONFIG ───────────────────────────────────────────────────
$ConfigFile = Join-Path $PSScriptRoot "cv_config.json"
if (-not (Test-Path $ConfigFile)) {
    Write-Host "Config file not found: $ConfigFile" -ForegroundColor Red
    exit 1
}
$Config = Get-Content $ConfigFile -Raw | ConvertFrom-Json

$PlanFile = $Config.plan_file
$IntervalSeconds = $Config.interval_seconds  # 300 = 5 minutes
$MaxIterations = $Config.max_iterations      # 0 = unlimited

$ClaudeEndpoint = $Config.claude.endpoint
$ClaudeApiKey = $Config.claude.api_key
$ClaudeModel = $Config.claude.model

$AgyEndpoint = $Config.agy.endpoint
$AgyApiKey = $Config.agy.api_key
$AgyModel = $Config.agy.model

$CodexEndpoint = $Config.codex.endpoint
$CodexApiKey = $Config.codex.api_key
$CodexModel = $Config.codex.model

$OutputDir = $Config.output_dir

# ─── HELPERS ──────────────────────────────────────────────────
function Invoke-AI {
    param(
        [string]$Endpoint,
        [string]$ApiKey,
        [string]$Model,
        [string]$Prompt,
        [string]$Role  # "claude", "agy", or "codex"
    )

    $Body = @{
        model = $Model
        messages = @(
            @{
                role = "user"
                content = $Prompt
            }
        )
        max_tokens = 4096
    } | ConvertTo-Json -Depth 10

    try {
        $Response = Invoke-RestMethod -Uri $Endpoint -Method Post -Headers @{
            "Authorization" = "Bearer $ApiKey"
            "Content-Type" = "application/json"
        } -Body $Body

        return $Response.choices[0].message.content
    }
    catch {
        Write-Host "  [$Role] Error: $_" -ForegroundColor Red
        return $null
    }
}

function Test-TaskDone {
    param(
        [string]$Endpoint,
        [string]$ApiKey,
        [string]$Model,
        [string]$CheckPrompt
    )

    $Body = @{
        model = $Model
        messages = @(
            @{
                role = "user"
                content = $CheckPrompt
            }
        )
        max_tokens = 100
    } | ConvertTo-Json -Depth 10

    try {
        $Response = Invoke-RestMethod -Uri $Endpoint -Method Post -Headers @{
            "Authorization" = "Bearer $ApiKey"
            "Content-Type" = "application/json"
        } -Body $Body

        $Content = $Response.choices[0].message.content.ToLower()
        return ($Content -match "done|complete|finished|yes")
    }
    catch {
        Write-Host "  [Check] Error: $_" -ForegroundColor Red
        return $false
    }
}

# ─── MAIN LOOP ────────────────────────────────────────────────
$PlanContent = Get-Content $PlanFile -Raw

# Extract prompts from the HTML plan
$ClaudePrompt = "Review the CV Building Plan.

$PlanContent

Output a summary for each cluster."

$AgyPrompt = "Create a 2-page CV based on the review.

$PlanContent

Tailoring rules:
1. Put the three requirements the listing names first at the top of the CV, in the listing's own words.
2. Write each bullet as action, scale and result.
3. Give one example for every essential criterion.
4. Describe teaching as designing and delivering learning.
5. Describe the university research and teaching experience (2017-2020, 2021-2023) as a multi-year research project.
6. Name tools and methods exactly.
7. State local authority and alternative provision experience explicitly.
8. Address the role family's likely gap in the supporting statement."

$CodexPrompt = "Polish the CV. Review it and ensure:
1. It mirrors the listing's own wording.
2. Each bullet is action, scale, result.
3. Every essential criterion has one example.
4. Teaching is described as designing and delivering learning.
5. The university research and teaching experience (2017-2020, 2021-2023) is described as a multi-year research project.
6. Tools and methods are named exactly.
7. Local authority and alternative provision experience is stated explicitly.
8. The role family's likely gap is addressed in the supporting statement.

Output the polished CV."

$CheckPrompt = "Is the task complete? Reply with 'done' if the CV is ready, or 'not done' if it needs more work."

$Iteration = 0
$AllDone = $false

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "CV Building Loop — Starting" -ForegroundColor Cyan
Write-Host "Interval: $IntervalSeconds seconds ($($IntervalSeconds / 60) minutes)" -ForegroundColor Cyan
Write-Host "Max iterations: $(if ($MaxIterations -eq 0) { 'unlimited' } else { $MaxIterations })" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

while (-not $AllDone) {
    $Iteration++
    $Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host ""
    Write-Host "[$Timestamp] Iteration $Iteration" -ForegroundColor Yellow

    # ── Claude: Review ──
    Write-Host "  [1/3] Claude — Reviewing plan..." -ForegroundColor Blue
    $ClaudeResult = Invoke-AI -Endpoint $ClaudeEndpoint -ApiKey $ClaudeApiKey -Model $ClaudeModel -Prompt $ClaudePrompt -Role "claude"
    if ($ClaudeResult) {
        $ClaudeFile = Join-Path $OutputDir "claude_review_$Iteration.md"
        $ClaudeResult | Out-File $ClaudeFile -Encoding UTF8
        Write-Host "    → Saved: $ClaudeFile" -ForegroundColor Green
    } else {
        Write-Host "    → Failed" -ForegroundColor Red
    }

    # ── Agy: Create ──
    Write-Host "  [2/3] Agy — Creating CV..." -ForegroundColor Blue
    $AgyResult = Invoke-AI -Endpoint $AgyEndpoint -ApiKey $AgyApiKey -Model $AgyModel -Prompt $AgyPrompt -Role "agy"
    if ($AgyResult) {
        $AgyFile = Join-Path $OutputDir "agy_cv_$Iteration.md"
        $AgyResult | Out-File $AgyFile -Encoding UTF8
        Write-Host "    → Saved: $AgyFile" -ForegroundColor Green
    } else {
        Write-Host "    → Failed" -ForegroundColor Red
    }

    # ── Codex: Polish ──
    Write-Host "  [3/3] Codex — Polishing CV..." -ForegroundColor Blue
    $CodexResult = Invoke-AI -Endpoint $CodexEndpoint -ApiKey $CodexApiKey -Model $CodexModel -Prompt $CodexPrompt -Role "codex"
    if ($CodexResult) {
        $CodexFile = Join-Path $OutputDir "codex_cv_$Iteration.md"
        $CodexResult | Out-File $CodexFile -Encoding UTF8
        Write-Host "    → Saved: $CodexFile" -ForegroundColor Green
    } else {
        Write-Host "    → Failed" -ForegroundColor Red
    }

    # ── Check if done ──
    Write-Host "  [Check] Asking AIs if tasks are done..." -ForegroundColor Blue
    $ClaudeDone = Test-TaskDone -Endpoint $ClaudeEndpoint -ApiKey $ClaudeApiKey -Model $ClaudeModel -CheckPrompt $CheckPrompt
    $AgyDone = Test-TaskDone -Endpoint $AgyEndpoint -ApiKey $AgyApiKey -Model $AgyModel -CheckPrompt $CheckPrompt
    $CodexDone = Test-TaskDone -Endpoint $CodexEndpoint -ApiKey $CodexApiKey -Model $CodexModel -CheckPrompt $CheckPrompt

    Write-Host "  [Check] Claude: $(if ($ClaudeDone) { 'DONE' } else { 'not done' })" -ForegroundColor $(if ($ClaudeDone) { 'Green' } else { 'Yellow' })
    Write-Host "  [Check] Agy: $(if ($AgyDone) { 'DONE' } else { 'not done' })" -ForegroundColor $(if ($AgyDone) { 'Green' } else { 'Yellow' })
    Write-Host "  [Check] Codex: $(if ($CodexDone) { 'DONE' } else { 'not done' })" -ForegroundColor $(if ($CodexDone) { 'Green' } else { 'Yellow' })

    if ($ClaudeDone -and $AgyDone -and $CodexDone) {
        $AllDone = $true
        Write-Host "========================================" -ForegroundColor Green
        Write-Host "All tasks complete! Final CVs saved." -ForegroundColor Green
        Write-Host "========================================" -ForegroundColor Green
        break
    }

    if ($MaxIterations -gt 0 -and $Iteration -ge $MaxIterations) {
        Write-Host "========================================" -ForegroundColor Yellow
        Write-Host "Max iterations reached ($MaxIterations). Stopping." -ForegroundColor Yellow
        Write-Host "========================================" -ForegroundColor Yellow
        break
    }

    # ── Wait ──
    Write-Host "  [Wait] Sleeping for $IntervalSeconds seconds ($($IntervalSeconds / 60) minutes)..." -ForegroundColor Cyan
    Start-Sleep -Seconds $IntervalSeconds
}

Write-Host "Loop finished at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Cyan