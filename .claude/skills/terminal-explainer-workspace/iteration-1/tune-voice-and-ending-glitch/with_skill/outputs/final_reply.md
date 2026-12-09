I made both changes. You'll need to regenerate the voice and then re-render.

**1. Less dramatic narrator** (`styles\voices\terminal-archivist.json`)
- `exaggeration` 0.25 → **0.15**. This is Chatterbox's emotion knob, and lower means flatter.
- `temperature` 0.6 → **0.5**. This gives a steadier delivery with less swing from line to line.
- `cfg_weight` stays at 0.30, so the pacing doesn't change.

These are the values from the **"E monotone"** row on the tuning page. You already have E takes of lines 4 and 9 in `voices\tuning\`, so you can hear the new delivery before regenerating anything (optional, see step 0 below). I also updated `terminal-archivist.md` to match the new values.

**2. Much heavier glitches on the SIGNAL LOST scene only** (`videos\λ-0331\narration\scenes.json`)
- Scene 13 (ENDING) now has `"voice_glitch": 10`, which gives it 10× the glitch rate of every other scene. Every other scene has no `voice_glitch` key, so they keep the current "glitch light" level.
- Why 10×: the last line is only about 3.4 s long. At the normal rate it gets roughly 0.2 stutters on average, which usually means none at all. At 10× you can expect about 2 stutters, 2-3 dropouts and 1 heavy bit-crush burst packed into that one line. The stutters make the line a bit longer, and the scene stretches to fit.
- I also changed `"output"` to `lambda-0331-v3.mp4`, so v2 isn't overwritten.

**What to run** (PowerShell, from the project root `C:\Users\ricon\Documents\Projects\video-ai`):

```powershell
# 0. (optional) hear "E monotone" first: serve the project, then open the tuning page
#    and compare the "E monotone" row with "B flat" (your current voice) on lines 4 and 9
tools\tts\chatterbox\.venv\Scripts\python.exe -m http.server 8765 --bind 127.0.0.1
#    -> http://localhost:8765/videos/%CE%BB-0331/voices/tuning/index.html   (Ctrl+C to stop the server)

# 1. regenerate ALL 13 voice lines with the new delivery (GPU, ~1-2 min)
powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 0331

# 2. check timings (optional), then do the full render -> videos\λ-0331\result\lambda-0331-v3.mp4
$env:PYTHONIOENCODING = 'utf-8'
tools\tts\chatterbox\.venv\Scripts\python.exe -W ignore tools\render\terminal_render.py 0331 info
tools\tts\chatterbox\.venv\Scripts\python.exe -W ignore tools\render\terminal_render.py 0331 all
```

Notes:
- All 13 lines have to be regenerated (no `--only`) because the delivery settings go into the WAV files at generation time. The glitches are added at render time, so the glitch change on its own would only need step 2.
- Run the full `all` render. Swapping in a new audio mix isn't enough, because the new voice lines and the extra stutters change each scene's length.
- When the render finishes, its log should say `13 voice lines`.

I can't listen to the audio, so I haven't heard either change. If the narrator still sounds too emotional, try `exaggeration` 0.10. If the ending glitches are too much or too little, change `"voice_glitch"` on scene 13: 6 is softer and 15 is heavier. After either change, run step 2 again. Changing exaggeration means running step 1 first as well.
