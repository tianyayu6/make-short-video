[CmdletBinding()]
param(
    [string]$RuntimeRoot = (Join-Path $env:LOCALAPPDATA "Codex\make-short-video-runtime"),
    [switch]$InstallSystemDependencies,
    [switch]$InstallModels
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"

function Refresh-ProcessPath {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$machine;$user;$env:Path"
}

function Find-BundledPython {
    $candidates = @(
        (Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe")
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { return $cmd.Source }
    throw "Python 3.10+ was not found. Install Python or run inside Codex Desktop with its bundled runtime."
}

function Ensure-WingetPackage {
    param([string]$CommandName, [string]$PackageId)
    if (Get-Command $CommandName -ErrorAction SilentlyContinue) { return $true }
    if (-not $InstallSystemDependencies) { return $false }
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "winget is required to install $PackageId."
    }
    & winget.exe install --exact --id $PackageId --accept-package-agreements --accept-source-agreements --silent
    if ($LASTEXITCODE -ne 0) { throw "winget failed to install $PackageId (exit $LASTEXITCODE)." }
    Refresh-ProcessPath
    return [bool](Get-Command $CommandName -ErrorAction SilentlyContinue)
}

Refresh-ProcessPath
New-Item -ItemType Directory -Force -Path $RuntimeRoot | Out-Null
$nodeRoot = Join-Path $RuntimeRoot "node"
$venvRoot = Join-Path $RuntimeRoot "python\.venv"
$modelRoot = Join-Path $RuntimeRoot "models"
$cacheRoot = Join-Path $RuntimeRoot "cache"
New-Item -ItemType Directory -Force -Path $modelRoot, $cacheRoot | Out-Null

$status = [ordered]@{
    runtime_root = $RuntimeRoot
    node = $false
    hyperframes = $false
    gsap = $false
    python = $false
    piper = $false
    g2pw = $false
    faster_whisper = $false
    ffmpeg = $false
    ffprobe = $false
    espeak_ng = $false
    chrome = $false
}

$status.node = [bool](Get-Command node.exe -ErrorAction SilentlyContinue)
if (-not $status.node) { throw "Node.js 22+ is required." }

$ffmpegReady = Ensure-WingetPackage -CommandName "ffmpeg.exe" -PackageId "Gyan.FFmpeg"
$ffprobeReady = [bool](Get-Command ffprobe.exe -ErrorAction SilentlyContinue)
$espeakReady = Ensure-WingetPackage -CommandName "espeak-ng.exe" -PackageId "eSpeak-NG.eSpeak-NG"
$status.ffmpeg = $ffmpegReady
$status.ffprobe = $ffprobeReady
$status.espeak_ng = $espeakReady

$hyperframes = Join-Path $nodeRoot "node_modules\.bin\hyperframes.cmd"
$gsap = Join-Path $nodeRoot "node_modules\gsap\dist\gsap.min.js"
if ((-not (Test-Path -LiteralPath $hyperframes)) -or (-not (Test-Path -LiteralPath $gsap))) {
    if ($InstallModels) {
        New-Item -ItemType Directory -Force -Path $nodeRoot | Out-Null
        & npm.cmd install --prefix $nodeRoot --no-fund --no-audit --save-exact hyperframes@0.7.64 gsap@3.14.2
        if ($LASTEXITCODE -ne 0) { throw "npm failed to install the pinned HyperFrames runtime." }
    }
}
$status.hyperframes = Test-Path -LiteralPath $hyperframes
$status.gsap = Test-Path -LiteralPath $gsap

$basePython = Find-BundledPython
if (-not (Test-Path -LiteralPath (Join-Path $venvRoot "Scripts\python.exe"))) {
    if ($InstallModels) {
        & $basePython -m venv $venvRoot
        if ($LASTEXITCODE -ne 0) { throw "Failed to create the local Python environment." }
    }
}
$venvPython = Join-Path $venvRoot "Scripts\python.exe"
$venvScripts = Join-Path $venvRoot "Scripts"
$status.python = Test-Path -LiteralPath $venvPython

if ($status.python -and $InstallModels) {
    & $venvPython -m pip install --disable-pip-version-check --upgrade pip
    & $venvPython -m pip install --disable-pip-version-check --timeout 120 --retries 8 `
        --index-url https://download.pytorch.org/whl/cpu torch
    if ($LASTEXITCODE -ne 0) { throw "pip failed to install the local CPU speech dependency." }
    & $venvPython -m pip install --disable-pip-version-check `
        piper-tts==1.4.2 g2pw==0.1.1 unicode-rbnf==2.4.0 sentence-stream==1.3.0 requests==2.28.1 `
        faster-whisper==1.2.1 soundfile==0.14.0 numpy==2.5.1
    if ($LASTEXITCODE -ne 0) { throw "pip failed to install the local speech runtime." }
}

if ($status.python) {
    & $venvPython -c "import piper" 2>$null
    $status.piper = ($LASTEXITCODE -eq 0)
    & $venvPython -c "import g2pw" 2>$null
    $status.g2pw = ($LASTEXITCODE -eq 0)
    & $venvPython -c "import faster_whisper" 2>$null
    $status.faster_whisper = ($LASTEXITCODE -eq 0)
}

$piperRoot = Join-Path $modelRoot "piper"
$piperVoiceName = "zh_CN-xiao_ya-medium"
$piperModel = Join-Path $piperRoot "$piperVoiceName.onnx"
if ($status.python -and $InstallModels -and -not (Test-Path -LiteralPath $piperModel)) {
    New-Item -ItemType Directory -Force -Path $piperRoot | Out-Null
    & $venvPython -m piper.download_voices --data-dir $piperRoot $piperVoiceName
    if ($LASTEXITCODE -ne 0) { throw "Failed to cache the local Piper Mandarin voice." }
}
$status.piper = $status.piper -and (Test-Path -LiteralPath $piperModel)

if ($status.hyperframes -and $InstallModels) {
    $env:Path = "$venvScripts;$env:Path"
    $env:HF_HOME = $cacheRoot
    & $hyperframes browser ensure
    if ($LASTEXITCODE -ne 0) { throw "HyperFrames could not install its rendering browser." }
    $probe = Join-Path $RuntimeRoot "tts-probe.wav"
    Push-Location $piperRoot
    try {
        $piperArgs = @(
            "-m", "piper", "-m", $piperModel, "-f", $probe,
            "--length-scale", "1.08", "--noise-scale", "0.55", "--noise-w-scale", "0.65",
            "--", "本地语音测试。"
        )
        & $venvPython @piperArgs
    } finally {
        Pop-Location
    }
    if ($LASTEXITCODE -ne 0) { throw "Piper Mandarin TTS probe failed." }
    if (Test-Path -LiteralPath $probe) { Remove-Item -LiteralPath $probe -Force }
    & $venvPython -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8', download_root=r'$modelRoot')"
    if ($LASTEXITCODE -ne 0) { throw "Failed to cache the local Whisper model." }
}
$status.g2pw = $status.g2pw -and (Test-Path -LiteralPath (Join-Path $piperRoot "g2pW\g2pw.onnx"))

if ($status.hyperframes) {
    # `hyperframes doctor` reports optional tools such as Docker on stderr.
    # Run it through cmd so those advisory lines do not become terminating
    # PowerShell error records under ErrorActionPreference=Stop.
    $doctorText = (& cmd.exe /d /c "`"$hyperframes`" doctor 2>&1" | Out-String)
    $chromeCache = Join-Path $env:USERPROFILE ".cache\hyperframes\chrome"
    $cachedChrome = Get-ChildItem -LiteralPath $chromeCache -Recurse -File -Filter "chrome-headless-shell.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    $status.chrome = [bool]$cachedChrome -or ($doctorText -match "Chrome\s+.*cache:")
}

$statusPath = Join-Path $RuntimeRoot "runtime-status.json"
$status | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $statusPath -Encoding utf8

$required = @("node", "hyperframes", "gsap", "python", "piper", "g2pw", "faster_whisper", "ffmpeg", "ffprobe", "espeak_ng", "chrome")
$missing = @($required | Where-Object { -not $status[$_] })
$status | Format-List
Write-Host "Status file: $statusPath"
if ($missing.Count -gt 0) {
    Write-Error ("Missing: " + ($missing -join ", ") + ". Re-run with -InstallSystemDependencies -InstallModels.")
    exit 2
}

Write-Host "make-short-video runtime is ready."

