[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ProjectDir,
    [string]$RuntimeRoot = (Join-Path $env:LOCALAPPDATA "Codex\make-short-video-runtime"),
    [string]$Voice = "zh_CN-xiao_ya-medium",
    [ValidateRange(0.7, 1.2)][double]$Speed = 1.0,
    [ValidateSet("warm", "dark", "hopeful")][string]$Mood = "warm",
    [switch]$NoBgm,
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
$env:Path = "$machinePath;$userPath;$env:Path"
$project = (Resolve-Path -LiteralPath $ProjectDir).Path
$scriptPath = Join-Path $project "script.txt"
if (-not (Test-Path -LiteralPath $scriptPath)) { throw "script.txt not found in $project" }

$runtimePython = Join-Path $RuntimeRoot "python\.venv\Scripts\python.exe"
$venvScripts = Join-Path $RuntimeRoot "python\.venv\Scripts"
$modelRoot = Join-Path $RuntimeRoot "models"
foreach ($required in @($runtimePython)) {
    if (-not (Test-Path -LiteralPath $required)) { throw "Runtime dependency missing: $required. Run bootstrap.ps1 first." }
}
$ffmpeg = (Get-Command ffmpeg.exe -ErrorAction Stop).Source
$ffprobe = (Get-Command ffprobe.exe -ErrorAction Stop).Source
$env:Path = "$venvScripts;$env:Path"
$env:HF_HOME = Join-Path $RuntimeRoot "cache"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"

$audioDir = Join-Path $project "audio"
$captionDir = Join-Path $project "captions"
New-Item -ItemType Directory -Force -Path $audioDir, $captionDir | Out-Null
$raw = Join-Path $audioDir "narration-raw.wav"
$narration = Join-Path $audioDir "narration.wav"
$bgm = Join-Path $audioDir "bgm.wav"
$master = Join-Path $audioDir "master.wav"
if ((Test-Path -LiteralPath $master) -and -not $Force) {
    throw "audio/master.wav already exists. Use -Force only when intentionally regenerating audio."
}

$piperRoot = Join-Path $modelRoot "piper"
$piperModel = Join-Path $piperRoot "$Voice.onnx"
if (-not (Test-Path -LiteralPath $piperModel)) {
    throw "Local Piper voice not found: $piperModel. Run bootstrap.ps1 -InstallModels."
}
$lengthScale = (1.08 / $Speed).ToString("0.###", [Globalization.CultureInfo]::InvariantCulture)
Push-Location $piperRoot
try {
    & $runtimePython -m piper -m $piperModel -i $scriptPath -f $raw `
        --length-scale $lengthScale --noise-scale 0.55 --noise-w-scale 0.65 --sentence-silence 0.24
} finally {
    Pop-Location
}
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $raw)) { throw "Local Piper narration generation failed." }

$voiceFilter = "highpass=f=62,lowpass=f=14500,equalizer=f=180:t=q:w=1.1:g=-1.5,equalizer=f=3200:t=q:w=0.9:g=1.2,acompressor=threshold=0.18:ratio=1.5:attack=25:release=220:makeup=1.05,loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000"
& $ffmpeg -hide_banner -loglevel error -y -i $raw -af $voiceFilter -ar 48000 -ac 1 $narration
if ($LASTEXITCODE -ne 0) { throw "Narration post-processing failed." }

& $runtimePython (Join-Path $PSScriptRoot "align_transcript.py") `
    --audio $narration --script $scriptPath --out-dir $captionDir `
    --model small --language zh --model-dir $modelRoot --min-coverage 0.90
if ($LASTEXITCODE -ne 0) { throw "Narration alignment failed or coverage was below the safety threshold." }

$alignment = Get-Content -LiteralPath (Join-Path $captionDir "alignment.json") -Raw | ConvertFrom-Json
if ([double]$alignment.exact_match_ratio -lt 0.90) {
    throw "Narration exact-match ratio is $($alignment.exact_match_ratio), below 0.90. Regenerate or fix pronunciation before rendering."
}

$durationText = (& $ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 $narration | Select-Object -First 1)
$duration = [double]::Parse($durationText.Trim(), [Globalization.CultureInfo]::InvariantCulture)
if ($duration -ge 59.0) { throw "Narration is $([math]::Round($duration, 2)) seconds; shorten the script before rendering." }
if ($duration -le 3.0) { throw "Narration is too short." }

if (-not $NoBgm) {
    $titleSeed = (Get-Content -LiteralPath $scriptPath -Raw -Encoding UTF8).Trim()
    & $runtimePython (Join-Path $PSScriptRoot "generate_bgm.py") `
        --duration $duration --mood $Mood --seed $titleSeed --output $bgm
    if ($LASTEXITCODE -ne 0) { throw "Local BGM generation failed." }
    $fadeStart = [math]::Max(0.0, $duration - 3.0).ToString("0.###", [Globalization.CultureInfo]::InvariantCulture)
    $mixFilter = "[1:a]highpass=f=55,lowpass=f=9000,volume=0.80,afade=t=in:st=0:d=1.8,afade=t=out:st=${fadeStart}:d=3[bed];[bed][0:a]sidechaincompress=threshold=0.06:ratio=3:attack=60:release=800:makeup=1[ducked];[0:a][ducked]amix=inputs=2:duration=first:dropout_transition=0:weights='1 1':normalize=0,alimiter=limit=0.95,aresample=48000[out]"
    & $ffmpeg -hide_banner -loglevel error -y -i $narration -i $bgm -filter_complex $mixFilter -map "[out]" -ar 48000 -ac 2 $master
} else {
    & $ffmpeg -hide_banner -loglevel error -y -i $narration -af "aresample=48000" -ar 48000 -ac 2 $master
}
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $master)) { throw "Final audio mix failed." }

$result = [ordered]@{
    ok = $true
    duration = [math]::Round($duration, 3)
    voice = $Voice
    tts_engine = "piper-tts 1.4.2"
    speed = $Speed
    bgm_enabled = -not $NoBgm
    mood = if ($NoBgm) { $null } else { $Mood }
    alignment_coverage = $alignment.coverage
    exact_match_ratio = $alignment.exact_match_ratio
    narration = "audio/narration.wav"
    bgm = if ($NoBgm) { $null } else { "audio/bgm.wav" }
    master = "audio/master.wav"
}
$info = Join-Path $audioDir "audio-info.json"
$result | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $info -Encoding utf8
$result | ConvertTo-Json -Depth 4

