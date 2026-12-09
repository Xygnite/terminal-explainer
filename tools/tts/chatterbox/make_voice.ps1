# Make voice files for a topic with Chatterbox.
#   powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 0331
#   ...make_voice.ps1 0331 --style terminal-archivist --only 3,7
# The topic can be part of the folder name (e.g. 0331 for videos\λ-0331).
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = (Resolve-Path (Join-Path $here '..\..\..')).Path
$env:HF_HOME = Join-Path $root 'tools\tts\models\huggingface'
$env:PYTHONIOENCODING = 'utf-8'
& (Join-Path $here '.venv\Scripts\python.exe') (Join-Path $here 'make_voice_chatterbox.py') @args
