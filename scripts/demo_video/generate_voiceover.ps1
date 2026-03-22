param(
    [string]$InputPath = "",
    [string]$OutputPath = "",
    [string]$VoiceName = "Microsoft Zira Desktop",
    [int]$Rate = 1
)

$ErrorActionPreference = "Stop"

if (-not $InputPath) {
    $InputPath = Join-Path $PSScriptRoot "narration.txt"
}

if (-not $OutputPath) {
    $repoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
    $OutputPath = Join-Path (Join-Path $repoRoot "artifacts\demo_video") "watchtower-voice.wav"
}

$outputDir = Split-Path $OutputPath -Parent
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null

Add-Type -AssemblyName System.Speech

$text = Get-Content -Raw -Path $InputPath
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SelectVoice($VoiceName)
$synth.Rate = $Rate
$synth.Volume = 100
$synth.SetOutputToWaveFile($OutputPath)
$synth.Speak($text)
$synth.Dispose()

Write-Output $OutputPath
