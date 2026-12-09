# Built-in Windows voice. Reads <topic>\narration\narration.txt (one segment per line)
# and writes <topic>\voices\seg01.wav, seg02.wav, ...
# Usage (from inside a topic folder):
#   powershell -ExecutionPolicy Bypass -File ..\..\tools\tts\make_voice_windows.ps1
# or pass a topic folder:  -Topic ..\videos\some-topic
param([string]$Topic = (Get-Location).Path, [string]$Voice = 'Microsoft David Desktop', [int]$Rate = -1)
Add-Type -AssemblyName System.Speech
$Topic = (Resolve-Path $Topic).Path
$src = Join-Path $Topic 'narration\narration.txt'
if (-not (Test-Path $src)) { Write-Error "No narration.txt at $src"; exit 1 }
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }
Write-Host "Installed voices: $($voices -join ', ')"
if ($voices -contains $Voice) { $s.SelectVoice($Voice) }
Write-Host "Using voice: $($s.Voice.Name)"
$s.Rate = $Rate
$out = Join-Path $Topic 'voices'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$lines = Get-Content $src -Encoding UTF8 | Where-Object { $_.Trim() -ne '' }
$i = 0
foreach ($line in $lines) {
  $i++
  $f = Join-Path $out ('seg{0:D2}.wav' -f $i)
  $s.SetOutputToWaveFile($f); $s.Speak($line); Write-Host "Saved $f"
}
$s.SetOutputToNull(); $s.Dispose()
Write-Host "Done: $i voice files in $out"
