Done. I changed three files:

**1. Calmer narrator:** `styles\voices\terminal-archivist.json`
- `exaggeration` 0.25 → **0.15** (flatter, less emotion)
- `temperature` 0.6 → **0.5** (steadier, less up and down between sentences)
- `cfg_weight` stays at 0.30, so the pacing doesn't change.

These are the settings of preset "E monotone" from the earlier tuning run. You can hear it before regenerating anything: `videos\λ-0331\voices\tuning\E_seg09_glitch-light.wav` (compare it with `B_seg09_glitch-light.wav`, which is what you have now). I also updated `terminal-archivist.md` to match.

**2. Heavier glitches on the SIGNAL LOST scene only:** `videos\λ-0331\narration\scenes.json`
- I added `"voice_glitch": 10` to scene 13 (the ENDING / SIGNAL LOST scene). That makes stutters, dropouts and crush bursts 10x as frequent in that line. On a line this short (~3.4 s), that's about 5 glitches instead of 0 or 1. All other scenes are untouched.
- I also changed `"output"` to `lambda-0331-v3.mp4`, so v2 isn't overwritten and you can compare the two.

**What to run** (PowerShell, from the project root `C:\Users\ricon\Documents\Projects\video-ai`):

```powershell
# 1. regenerate all 13 voice lines with the calmer delivery (~2-3 min on the GPU; overwrites voices\seg01-13.wav)
powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 0331

# 2. render the video (the glitches are added here, at render time)
tools\tts\chatterbox\.venv\Scripts\python.exe tools\render\terminal_render.py 0331 all
```

The result is `videos\λ-0331\result\lambda-0331-v3.mp4`.

Adjusting the ending glitch doesn't require regenerating the voice. Change the `voice_glitch` number on scene 13 (higher = more broken) and run only step 2 again. If the narrator still sounds too dramatic, try `exaggeration` 0.10 and run both steps again.
