# One-time install of Chatterbox TTS into tools\tts\chatterbox\.venv
# Model weights are kept in tools\tts\models\huggingface (not your user profile).
# Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File <project>\tools\tts\chatterbox\install_chatterbox.ps1
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = (Resolve-Path (Join-Path $here '..\..\..')).Path
$env:HF_HOME = Join-Path $root 'tools\tts\models\huggingface'
New-Item -ItemType Directory -Force -Path $env:HF_HOME | Out-Null
$venv = Join-Path $here '.venv'
$vpy  = Join-Path $venv 'Scripts\python.exe'

Write-Host "== Checking for Python 3.11 (Chatterbox is tested on 3.11)"
$pyTag = '-3.11'
& py $pyTag --version 2>$null
if ($LASTEXITCODE -ne 0) {
  # uv/Astral installs register under their own tag (e.g. -V:Astral/CPython3.11.15), not -3.11
  $m = (& py -0) | Select-String -Pattern '(-V:\S*3\.11\S*)' | Select-Object -First 1
  if ($m) { $pyTag = $m.Matches[0].Groups[1].Value; & py $pyTag --version }
}
if ($LASTEXITCODE -ne 0) {
  Write-Host "Python 3.11 not found. Install it with:  winget install Python.Python.3.11  then run this script again."
  exit 1
}
if (-not (Test-Path $vpy)) { & py $pyTag -m venv $venv }
# setuptools<81: chatterbox's watermarker (resemble-perth) still imports pkg_resources
& $vpy -m pip install -U pip "setuptools<81" wheel

Write-Host "== Installing chatterbox-tts (this pulls PyTorch, ~2-3 GB)"
& $vpy -m pip install chatterbox-tts
if ($LASTEXITCODE -ne 0) {
  Write-Host "chatterbox-tts failed to install. Copy the red error text above and send it to Claude."
  exit 1
}

# pip installs the CPU build of PyTorch on Windows. If there is an NVIDIA GPU, swap in the CUDA build
# of the same version so voices generate in seconds instead of minutes.
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
  $tv = (& $vpy -c "import torch; print(torch.__version__.split('+')[0])").Trim()
  Write-Host "== NVIDIA GPU found. Installing CUDA build of torch $tv"
  & $vpy -m pip install --force-reinstall --no-deps "torch==$tv" "torchaudio==$tv" --index-url https://download.pytorch.org/whl/cu126
}
& $vpy -c "import torch; print('CUDA available:', torch.cuda.is_available())"

Write-Host "== Downloading Chatterbox model weights into tools\tts\models (first time only)"
& $vpy -c "from chatterbox.tts import ChatterboxTTS; ChatterboxTTS.from_pretrained(device='cpu'); print('Chatterbox ready.')"
if ($LASTEXITCODE -ne 0) { Write-Host "Weight download failed. Send the error to Claude."; exit 1 }
Write-Host "Done. Make voices with:  powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 <topic>"
