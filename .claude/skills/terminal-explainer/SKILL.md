---
name: terminal-explainer
description: Make "Corrupted Terminal" explainer videos about any written source (game lore, SCP files, ...) in this video-ai project, from source notes to a finished voiced MP4. Use this whenever the user wants a new video topic, wants to write or change narration, scenes or on-screen text, generate, redo or tune the AI voice-over (Chatterbox, reference clip, glitches, stutter, effects), add a CCTV hook opener, video panels, camera-feed scenes or Blender clips, change the renderer, render or re-render a video, fix something in a render (no voice, clicks too loud, timing, fonts, loudness), or asks how the video pipeline works, even if they don't name the pipeline or the scripts.
---

# Corrupted Terminal explainer videos

The video is a failing maintenance terminal reading recovered files aloud: an amber CRT "operating
system" (boxed top bar, file windows with hatched borders, chunky pixel text on a grimy brown
screen), a synthesized hum/click/beep bed, and a calm cloned narrator with light digital glitches.
`"theme": "green"` in scenes.json brings back the first, green-phosphor look. The amber look is
modelled on the user's game screenshots: keep the aesthetic, never the game's name, logo or icons.
Everything is driven by files in `videos/<topic>/`; the scripts in `tools/` never need editing for a
new topic.

Read these before changing look or voice; they are the house style and the reasons behind it:
- `styles/video/corrupted-terminal.md`: frame, palette, scene types, timing rules, content rules
- `styles/voices/terminal-archivist.md` + `.json`: voice settings, post-FX, narration writing rules
- `notes/HANDOVER.md`: current status and what was tried

## Pipeline

```
references/ ─► narration/narration.txt ─► voices/segNN.wav ─► narration/scenes.json ─► result/<output>.mp4
 (sources)       one line = one scene       Chatterbox clone     on-screen text            terminal_render.py all
                                                                      ▲
                                            clips/*.mp4 (optional) ───┘  our own Blender renders: hook, panels, feeds
```

All commands run from the project root in PowerShell. `PY` below means
`tools\tts\chatterbox\.venv\Scripts\python.exe`: that venv has torch, Chatterbox, numpy, scipy,
pillow and librosa, so the renderer uses it too. Topics can be named by part of the folder name
(`0331` finds `videos\λ-0331`), which matters because `λ` is awkward to type.

### 1. New topic
Copy `videos\_template` to `videos\<topic>`. Put source captures in `references\` and fill in
`references\sources.md` (links, license, credit line), then add a `## Topic rules` section there:
the license and credit line, what to leave out (mechanics, invented events, ...), anything the user ruled
for this topic. Read that section before writing narration and keep it current. Plain HTTP fetching of the wiki is blocked,
but the pages the user names load normally in the built-in browser pane: open each with
`preview_start {url}` / `navigate` and read it with `get_page_text` (this is how `videos/mass` was
sourced, 2026-12-08). Write your own summary of each page into `sources.md`; that file is then the
only fact source. Read only the pages asked for, no crawling. If a page shows a bot check, stop and
ask the user to capture it as PDF/text instead.

### 2. Narration (`narration/narration.txt`)
One line = one scene = one voice file, 8-20 s spoken (roughly 25-60 words). Rules, with reasons:
- Facts only from `references/`; unknowns become "data unavailable", never invented. The videos are
  lore explainers and fans will check them.
- Follow the topic's `## Topic rules` in `references/sources.md` (scope, license, what to leave out).
- Paraphrase; at most one short direct quote per source document.
- Spell codes as they should be spoken ("lambda zero three three one", "U zero one", "Day two hundred
  sixteen"): the TTS reads text literally.
- No em dashes or brackets; commas and full stops make the pauses.
- Past tense for records, present tense for standing orders.
- With a hook (see Hook), line 1 is the hook line: one short factual sentence or three that make
  the viewer stay ("Anything that moves into it is gone. Light included. And it is still growing.").
- The generator joins sentences under 6 words onto the next one, because Chatterbox babbles on
  1-3 word inputs. Lists like "A: the Broodmother. B: the Aunt." are fine for that reason.
  `split_line()` asserts every word is spoken once, in order: a past bug there dropped one sentence
  and spoke the next one twice whenever a line ended on a short sentence (fixed 2026-12-08).

### 3. Voice
```
powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 <topic>
powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 <topic> --only 3,7
```
Runs on the GPU in about 1-2 min for 13 lines; run it in the background. The voice is cloned from
`styles/voices/terminal-archivist-ref.wav` (the user's own clip). Delivery settings live in
`terminal-archivist.json`. A new reference clip should be 10-20 s of clean speech from the user or a
voice they have rights to; trim it to mono 24 kHz WAV with ffmpeg and point `"reference"` at it.

Read the generator's log: normal lines run about 2.2-2.9 words/s, and it prints `CHECK segNN` outside
1.6-4 words/s. That is almost always Chatterbox stalling on one sentence (seconds of silence after a
few words; `videos/mass` line 1 came out 47 s for 20 words) or babbling. The seed is fixed per line,
so re-running the same text gives the same take: reword the sentence slightly, then `--only NN`.
A sentence the model repeats inside normal timing is not caught; the user hears those.

Cutting a narration line: delete it, rename the later `segNN.wav` files down by one and renumber
their `"seg"` in scenes.json, instead of regenerating lines that didn't change. Inserting one (e.g. a
hook line 1 into a finished topic): rename the later files up by one, highest first so nothing is
overwritten, bump their `"seg"`, then generate only the new line with `--only N`.

**Tuning** (when the user dislikes how it sounds): `PY tools\tts\chatterbox\tune_voice.py <topic>
--lines 4,9` renders delivery presets × post-FX variants into `voices\tuning\index.html`. Edit the
`DELIVERY` / `POST` dicts at the top of `tune_voice.py` to try other values; `--post-only` redoes only
the FX columns from existing takes (seconds instead of minutes). To play the page in the browser
pane, serve the project with the `files` config in `.claude/launch.json` and open
`http://localhost:8765/videos/<url-encoded topic>/voices/tuning/index.html`; a `file://` page can't
load the audio there. Copy the winner into the style JSON (delivery at top level, FX under `"post"`).
You can't hear audio, so the user picks; describe each option in words they can judge.

### 4. Scenes (`narration/scenes.json`)
One entry per narration line with `"seg": n`, plus an unvoiced CREDITS scene at the end. On-screen
text is a terse "file" version of what the voice says, not a transcript: field rows with leader dots,
UPPERCASE, about 52 chars per line next to an image panel and 75 without. Read
`references/scenes-json.md` (in this skill folder) for every key, the scene types and a worked example; copy
the closest scene from `videos/λ-0331/narration/scenes.json`, `videos/mass/narration/scenes.json`
(a creature with linked entries for its other forms) or `videos/scp-094/narration/scenes.json`
(hook, video panels, CAM FEEDs) rather than starting blank.

`"voice_glitch"` per scene scales the voice glitches: raise it on corrupted scenes, 0 for clean ones.

Disk intro: an unvoiced first scene `{"type": "DISK", "disk": {"label": "...", "files": [...], "open": 0}}`
plays a gloved hand inserting a floppy, the disk being mounted and the file opened (about 11.3 s). Name the files after the
topic's real source documents; the label is our own invention, keep it in the topic's in-world style.

Image panel: `"image": {"src": "images/hatch.png", "label": "ACCESS HATCH 07-A"}` shows any picture
from the topic folder, converted to the panel's dithered look in the theme colour (any size or colour works; high
contrast shapes read best). Without `src` it shows the built-in larva silhouette (only if the topic's rules allow it). The picture must be the user's own or generic: never game art, screenshots
or wiki images. Put it in `videos/<topic>/images/`.

Video panel: the same `image` key with a `.mp4/.mov/.webm/.mkv` `src` (`clips/x.mp4`) plays looping footage in the
panel, with REC and a timecode added automatically. CAM FEED scene: `"feed": {"clip", "cam", "status",
"reconstruction"}` fills the content window with footage and puts the text on a dark band; use it for 2-3
moments where the footage matters more than the text. Staged or rendered footage showing people or events gets
`"reconstruction": true`, on feeds as on hooks. Keys: `references/scenes-json.md`.

### Hook
An optional opener before the DISK intro: a first scene `{"seg": 1, "type": "HOOK", "hook": {"clip": "clips/hook.mp4", "cam": ..., "sub": ..., "status": ..., "reconstruction": true}}`
shows full-screen CCTV footage while the first voice line plays, then pulls back onto the terminal. Rule:
recreate a written event as closely as the text allows. If the sources hold no usable event, invent one from
the sources' facts and set `"reconstruction": true` (the readout then shows RECONSTRUCTION). The spoken hook
line stays factual either way. Follow the hook with the DISK scene (it continues from the hook by itself,
from the console view, without the CRT power-on). The hook is built for the amber theme; in `"theme": "green"`
it still shows the amber window frame during the pull-back.

### Clips
Footage is our own or the user's, never game art, wiki images or third-party video. Made in Blender: one
low-poly grey room per topic, fixed cameras, flat mannequins, sizes from `sources.md`. All 30 fps H.264:
- hook: 1280x720, at least the hook scene length + 5 s (it loops when shorter, and the following DISK keeps
  showing it; `info` prints the scene length). Animate the event, then hold.
- CAM FEED: 1280x720, 6-10 s, seamless loop (last frame flows into the first).
- video panel: 640x480, 4-6 s, seamless loop.
The renderer decodes at most 30 s of a clip. Build everything from one bpy script, run headless:
`"C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 -P videos/<topic>/clips/build_<name>.py`
(engine BLENDER_EEVEE; `videos/scp-094/clips/build_room094.py` is a worked example with `--stills` for quick
checks and per-clip args). Rendering all clips takes 10-30 min; run it in the background. The script is
the record and is tracked in git; the `.blend` and `.mp4` files are git-ignored. The Blender MCP may help
when connected, but don't depend on it. Check each clip: ffprobe (size, fps, duration), a few extracted
frames, and first vs last frame for loops.

### 5. Render
```
PY -W ignore tools\render\terminal_render.py <topic> info            # timings, typing speed per scene
PY -W ignore tools\render\terminal_render.py <topic> stills s3@end   # frames -> build\stills\
PY -W ignore tools\render\terminal_render.py <topic> all             # clips + mix + join -> result\
```
`all` takes a few minutes for ~3.5 min of video; run it in the background. Typing speed is fitted
to each voice line (finishes by 85% of it, slowed at most 1.6x); `info` flags scenes with too much
text. Scene length follows the processed voice, so changing voice FX (stutters add length) changes
timing and needs a full `all`, not just a re-mix. Bump `"output"` in scenes.json (`-v2`, `-v3`)
for a new version instead of overwriting one the user has already watched.

### 6. Verify before saying it's done
You can't watch or listen, so check what can be measured and say plainly what you didn't check:
- No `CHECK` warnings left in the voice log (see step 3).
- The render log's audio line says `N voice lines` with N equal to the number of voiced scenes (the
  mixer asserts the voice track isn't silent; a past refactor silently dropped every line).
- Video and audio stream durations match (`ffprobe -show_entries stream=codec_type,duration`).
- Loudness around -16 LUFS, true peak below about -1 dB
  (`ffmpeg -i out.mp4 -af ebur128=peak=true -vn -f null NUL`).
- Look at 3-5 stills (`stills s1@0.5 s4@end`: scenes are `s1`, `s2`, ... in play order, time in s or
  `end`): λ and █▓▒░ glyphs render, nothing runs off screen, corrupted rows look corrupted. With a hook,
  also the hook at 0.5 s and in each pull-back, the DISK at 0.3 s and ~4 s (footage must not jump back),
  and each CAM FEED (text inside the band, tags not overlapping).
- Send the MP4 with SendUserFile; files over 30 MB only reach the desktop app, so tell the user that.

## Changing the renderer or audio
New topics never need code changes. When `tools/render/` does change:
- Run `PY -W ignore tools\render\test_render.py` (plain asserts, prints `N passed`; several minutes).
  `test_existing_topics_unchanged` compares every topic's `info` with `tools/render/test_baseline_info.txt`,
  and md5 tests pin the no-hook audio and DISK frames, so finished videos can't drift silently.
- Changed a topic's scenes.json on purpose? Regenerate with `test_render.py --baseline`, then check
  `git diff` touches only that topic's section.
- Keep LF line endings (`core.autocrlf` is false): a CRLF rewrite shows the whole file as changed.
  Exception: `test_baseline_info.txt` is CRLF; keep it that way.
- The project is a local git repo (`master`, no remote). Work on a branch, commit with the
  Co-Authored-By trailer, merge when the user says so.

## Content and legal rules
- Fan-made: end on the credits card (source, license and credit line from `sources.md`'s Topic rules).
- No game art, wiki images or third-party footage on screen.
- Don't use a voice clip the user doesn't have rights to.

## Environment notes (Windows)
- Chatterbox install: `tools\tts\chatterbox\install_chatterbox.ps1`. It finds Python 3.11 under
  uv's `-V:Astral/...` tag and pins `setuptools<81` (perth imports `pkg_resources`).
- Model weights live in `tools\tts\models\huggingface` (`HF_HOME`); symlink warnings are harmless.
- Fonts: DejaVu Sans Mono if installed, else Cascadia Mono (ships with Windows 11; Consolas lacks ▮▯).
- Set `PYTHONIOENCODING=utf-8` when a script prints `λ`, or the console encoding error kills it.
