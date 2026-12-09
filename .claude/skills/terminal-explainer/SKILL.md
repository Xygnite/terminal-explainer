---
name: terminal-explainer
description: Make "Corrupted Terminal" lore explainer videos in this video-ai project, from source notes to a finished voiced MP4. Use this whenever the user wants a new video topic, wants to write or change narration, scenes or on-screen text, generate, redo or tune the AI voice-over (Chatterbox, reference clip, glitches, stutter, effects), render or re-render a video, fix something in a render (no voice, clicks too loud, timing, fonts, loudness), or asks how the video pipeline works, even if they don't name the pipeline or the scripts.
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
```

All commands run from the project root in PowerShell. `PY` below means
`tools\tts\chatterbox\.venv\Scripts\python.exe`: that venv has torch, Chatterbox, numpy, scipy,
pillow and librosa, so the renderer uses it too. Topics can be named by part of the folder name
(`0331` finds `videos\λ-0331`), which matters because `λ` is awkward to type.

### 1. New topic
Copy `videos\_template` to `videos\<topic>`. Put source captures in `references\` and fill in
`references\sources.md` (links, license, credit line). Plain HTTP fetching of the wiki is blocked,
but the pages the user names load normally in the built-in browser pane: open each with
`preview_start {url}` / `navigate` and read it with `get_page_text` (this is how `videos/mass` was
sourced, 2026-12-08). Write your own summary of each page into `sources.md`; that file is then the
only fact source. Read only the pages asked for, no crawling. If a page shows a bot check, stop and
ask the user to capture it as PDF/text instead.

### 2. Narration (`narration/narration.txt`)
One line = one scene = one voice file, 8-20 s spoken (roughly 25-60 words). Rules, with reasons:
- Facts only from `references/`; unknowns become "data unavailable", never invented. The videos are
  lore explainers and fans will check them.
- Lore only, no game mechanics (the user's rule, 2026-12-08). Leave out speeds, damage and health
  numbers, attack phases, Hard/Endless mode changes, debug stats, player tips, and developer comments
  about game design ("built to make you panic"). Wiki "Behavior", "Speed", "Damage", "Tips" sections
  are mechanics; "Lore", "Origin", "Present" are what to use. In-story events count as lore (the Mother
  warns of a beast, the Mass splits into the Face).
- Paraphrase; at most one short direct quote per source document (the wiki is CC BY-SA, the game
  text is someone else's).
- Spell codes as they should be spoken ("lambda zero three three one", "U zero one", "Day two hundred
  sixteen"): the TTS reads text literally.
- No em dashes or brackets; commas and full stops make the pauses.
- Past tense for records, present tense for standing orders.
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
their `"seg"` in scenes.json, instead of regenerating lines that didn't change.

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
the closest scene from `videos/λ-0331/narration/scenes.json` or `videos/mass/narration/scenes.json`
(a creature with linked entries for its other forms) rather than starting blank.

`"voice_glitch"` per scene scales the voice glitches: raise it on corrupted scenes, 0 for clean ones.

Disk intro: an unvoiced first scene `{"type": "DISK", "disk": {"label": "...", "files": [...], "open": 0}}`
plays a gloved hand inserting a floppy, the disk being mounted and the file opened (about 11.3 s). Name the files after the
topic's real source documents; the label is our own invention, keep it in the topic's in-world style.

Image panel: `"image": {"src": "images/hatch.png", "label": "ACCESS HATCH 07-A"}` shows any picture
from the topic folder, converted to the panel's dithered look in the theme colour (any size or colour works; high
contrast shapes read best). Without `src` it shows the built-in larva silhouette, so only use that
for grub/larva topics. The picture must be the user's own or generic: never game art, screenshots
or wiki images. Put it in `videos/<topic>/images/`.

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
- Look at 3-5 stills: λ and █▓▒░ glyphs render, nothing runs off screen, corrupted rows look corrupted.
- Send the MP4 with SendUserFile; files over 30 MB only reach the desktop app, so tell the user that.

## Content and legal rules
- Fan-made: end on the credits card (source + CC BY-SA 4.0 + game © line from `sources.md`).
- No game art or wiki images on screen; the image panel is a generic dithered silhouette.
- Don't use a voice clip the user doesn't have rights to.

## Environment notes (Windows)
- Chatterbox install: `tools\tts\chatterbox\install_chatterbox.ps1`. It finds Python 3.11 under
  uv's `-V:Astral/...` tag and pins `setuptools<81` (perth imports `pkg_resources`).
- Model weights live in `tools\tts\models\huggingface` (`HF_HOME`); symlink warnings are harmless.
- Fonts: DejaVu Sans Mono if installed, else Cascadia Mono (ships with Windows 11; Consolas lacks ▮▯).
- Set `PYTHONIOENCODING=utf-8` when a script prints `λ`, or the console encoding error kills it.
