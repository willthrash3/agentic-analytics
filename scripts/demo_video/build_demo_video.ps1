param(
    [string]$BaseUrl = "http://127.0.0.1:8000"
)

$ErrorActionPreference = "Stop"

$demoVideoDir = $PSScriptRoot
$repoRoot = Split-Path (Split-Path $demoVideoDir -Parent) -Parent
$artifactsDir = Join-Path $repoRoot "artifacts\demo_video"
New-Item -ItemType Directory -Force -Path $artifactsDir | Out-Null

Push-Location $demoVideoDir
try {
    if (-not (Test-Path (Join-Path $demoVideoDir "node_modules\playwright"))) {
        npm install
        if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
    }
    npx playwright install chromium
    if ($LASTEXITCODE -ne 0) { throw "playwright browser install failed." }
} finally {
    Pop-Location
}

python -m pip install imageio-ffmpeg
if ($LASTEXITCODE -ne 0) { throw "python dependency install failed." }
$env:DEMO_BASE_URL = $BaseUrl
node (Join-Path $demoVideoDir "record_demo.mjs")
if ($LASTEXITCODE -ne 0) { throw "demo recording failed." }
powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $demoVideoDir "generate_voiceover.ps1")
if ($LASTEXITCODE -ne 0) { throw "voiceover generation failed." }
python (Join-Path $demoVideoDir "render_video.py")
if ($LASTEXITCODE -ne 0) { throw "video rendering failed." }
