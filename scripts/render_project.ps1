[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ProjectDir,
    [ValidateSet("draft", "final")][string]$Mode = "draft",
    [string]$RuntimeRoot = (Join-Path $env:LOCALAPPDATA "Codex\make-short-video-runtime"),
    [switch]$SkipInspect
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
$env:Path = "$machinePath;$userPath;$env:Path"
$project = (Resolve-Path -LiteralPath $ProjectDir).Path
$runtimePython = Join-Path $RuntimeRoot "python\.venv\Scripts\python.exe"
$hyperframes = Join-Path $RuntimeRoot "node\node_modules\.bin\hyperframes.cmd"
$gsap = Join-Path $RuntimeRoot "node\node_modules\gsap\dist\gsap.min.js"
foreach ($required in @($runtimePython, $hyperframes, $gsap)) {
    if (-not (Test-Path -LiteralPath $required)) { throw "Runtime dependency missing: $required. Run bootstrap.ps1 first." }
}
if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) { throw "ffmpeg.exe is not available on PATH." }
if (-not (Get-Command ffprobe.exe -ErrorAction SilentlyContinue)) { throw "ffprobe.exe is not available on PATH." }

$qaDir = Join-Path $project "qa"
$renderDir = Join-Path $project "renders"
New-Item -ItemType Directory -Force -Path $qaDir, $renderDir | Out-Null

function Get-NextVersion {
    param([string]$Prefix)
    $highest = 0
    Get-ChildItem -LiteralPath $renderDir -File -Filter "$Prefix-v*.mp4" -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.BaseName -match "^$([regex]::Escape($Prefix))-v(\d+)$") {
            $highest = [math]::Max($highest, [int]$Matches[1])
        }
    }
    return ($highest + 1)
}

$version = Get-NextVersion -Prefix $Mode
$stem = "$Mode-v$version"
$renderPath = Join-Path $renderDir "$stem.mp4"
$videoOnlyPath = Join-Path $renderDir "$stem-video-only.mp4"
$projectReport = Join-Path $qaDir "project-validation-$stem.json"
$checkReport = Join-Path $qaDir "hyperframes-check-$stem.json"
$qaReport = Join-Path $qaDir "report-$stem.json"
$contactSheet = Join-Path $qaDir "contact-$stem.jpg"

& $runtimePython (Join-Path $PSScriptRoot "validate_project.py") $project --report $projectReport
if ($LASTEXITCODE -ne 0) { throw "project.json validation failed. See $projectReport" }
& $runtimePython (Join-Path $PSScriptRoot "build_composition.py") $project --gsap $gsap
if ($LASTEXITCODE -ne 0) { throw "HyperFrames composition generation failed." }

$manifest = Get-Content -LiteralPath (Join-Path $project "project.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$fps = [int]$manifest.spec.fps
$width = [int]$manifest.spec.width
$height = [int]$manifest.spec.height

Push-Location $project
try {
    & $hyperframes lint
    if ($LASTEXITCODE -ne 0) { throw "HyperFrames lint failed." }
    if (-not $SkipInspect) {
        $previousErrorPreference = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $checkOutput = (& $hyperframes check --json --snapshots --at-transitions --max-transition-samples 140 2>&1 | Out-String)
        $checkExitCode = $LASTEXITCODE
        $ErrorActionPreference = $previousErrorPreference
        $checkOutput | Set-Content -LiteralPath $checkReport -Encoding utf8
        if ($checkExitCode -ne 0) { throw "HyperFrames visual inspection failed. See $checkReport" }
    }
    $quality = if ($Mode -eq "final") { "high" } else { "draft" }
    $renderArgs = @("render", "--output", $videoOnlyPath, "--quality", $quality, "--fps", "$fps", "--strict")
    & $hyperframes @renderArgs
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $videoOnlyPath)) { throw "HyperFrames $Mode render failed." }
} finally {
    Pop-Location
}

$masterAudio = Join-Path $project ([string]$manifest.audio.master)
& ffmpeg.exe -hide_banner -loglevel error -y -i $videoOnlyPath -i $masterAudio `
    -map "0:v:0" -map "1:a:0" -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart $renderPath
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $renderPath)) { throw "Final local audio mux failed." }

$qaArgs = @(
    (Join-Path $PSScriptRoot "qa_video.py"),
    $renderPath,
    "--report", $qaReport,
    "--contact-sheet", $contactSheet,
    "--width", "$width",
    "--height", "$height",
    "--fps", "$fps",
    "--max-duration", "59"
)
$sceneTimes = @($manifest.scenes | ForEach-Object {
    $midpoint = ([double]$_.start + [double]$_.end) / 2.0
    $midpoint.ToString("0.###", [Globalization.CultureInfo]::InvariantCulture)
})
$endingTime = [math]::Max(0.0, [double]$manifest.spec.duration - 0.2).ToString("0.###", [Globalization.CultureInfo]::InvariantCulture)
$sceneTimes += $endingTime
$qaArgs += @("--times", ($sceneTimes -join ","))
if ($Mode -eq "final") { $qaArgs += "--final" }
& $runtimePython @qaArgs
if ($LASTEXITCODE -ne 0) { throw "Rendered video failed QA. See $qaReport" }

$result = [ordered]@{
    ok = $true
    mode = $Mode
    version = $version
    video = $renderPath
    report = $qaReport
    contact_sheet = $contactSheet
    check_report = if ($SkipInspect) { $null } else { $checkReport }
}
$result | ConvertTo-Json -Depth 4

