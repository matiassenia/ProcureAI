param([string]$Voice = 'Microsoft Sabina Desktop')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$parent = Join-Path $root '.local'
if (!(Test-Path -LiteralPath $parent)) { throw 'Ejecute primero capture.mjs para preparar .local/' }
$output = Join-Path $parent 'presentation'
if (!(Test-Path -LiteralPath $output)) { throw 'Falta el directorio local de captura' }
$manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'docs/presentation/capture-verification.json') | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $speaker.SelectVoice($Voice)
    $speaker.Rate = 0
    $index = 0
    foreach ($scene in $manifest.scenes) {
        $speaker.SetOutputToWaveFile((Join-Path $output ('voice-{0:d2}.wav' -f $index)))
        $speaker.Speak($scene.narration)
        $speaker.SetOutputToNull()
        $index++
    }
    "Narracion local generada: $index escenas; voz $Voice"
} finally { $speaker.Dispose() }
