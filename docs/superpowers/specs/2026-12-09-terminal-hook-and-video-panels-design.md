# Design: CCTV hook + video panels for the Corrupted Terminal renderer

Date: 2026-12-09. Status: draft for approval.

## Intent
Make the terminal pipeline universal: one renderer and one skill that can explain any source (White
Knuckle lore, SCP files, anything with a written record), in the current amber terminal look,
borrowing what works in the analysed SCP-094 short-form reference (notes/SCP-094-video-handoff.md):
a strong visual hook and moving security-camera footage instead of only still pictures.

The user's words (2026-12-09): the video opens on a hook that **zooms out to reveal it is a CCTV
recording playing in the terminal**, the scene moves on to **the disk-insert intro**, then the
explanation **continues in the terminal with graphics: photos and other CCTV recordings inside the
terminal** while the narrator explains.

## Goals
1. **HOOK scene** (new, optional, first in the video): full-screen CCTV footage with a camera
   readout, then a two-step pull-back: the footage shrinks into a window on the amber terminal, then
   the terminal is revealed as the monitor on the console, where the gloved hand inserts the disk.
2. **Disk intro after a hook**: continues from that console view instead of starting from black.
3. **Video panels**: the existing picture panel accepts a video clip as well as a still. Clips play
   (looped) in an amber window titled like `CAM 02 // DOOR`, in the panel's dithered pixel look.
3a. **Panel camera readout** (added 2026-12-09): video panels show a red blinking `● REC` and a
   running timecode over the clip; the camera name is the panel window's title.
3b. **CAM FEED scene** (added 2026-12-09): a scene type where the clip fills the whole terminal
   content window (amber dithered, window titled with the camera name), with the same readout and
   1-2 short text lines typed over a dark band at the bottom. For 2-3 key moments per video.
4. **Hook content rule** (skill, not code): if the sources describe an event that can be shown as
   CCTV footage (incident, experiment log, sighting), the hook recreates it as closely as the text
   allows. If not, the hook is an invented scene built only from the sources' facts, and its camera
   readout carries a `RECONSTRUCTION` tag.
5. **Universal skill**: White Knuckle-only rules move out of the general skill into each topic's
   own notes.

## Non-goals (this round)
- Vertical 1080x1920 output, word-timed captions, the yellow source-quote strip, paper inserts
  (chart/map/sticky note windows), 2-4 s shot cutting inside a narration line. All were discussed;
  none were asked for in this round. The design must not block them (keep sizes in constants).
- A second visual look (security-camera/paper look as its own theme).
- Re-rendering existing videos. Every new feature is opt-in per topic.
- Synthesised "sphere sounds" (nature/whisper). Hook audio uses existing cue types.

## Anti-goals (would be a failure even if it works)
- Clips that look pasted on: panel clips must get the same amber dither/pixel treatment as pictures.
- Invented events presented as record: an invented hook without the RECONSTRUCTION tag.
- Breaking current topics: λ-0331, mass, lambda-periphery, periphery and scp-094 must render
  byte-for-byte the same scene timings (`info` output unchanged).
- New heavy dependencies. Video decoding uses ffmpeg (already required), not OpenCV.
- Game art, wiki images or someone else's footage in clips.

## Constraints (from the project as it is)
- `tools/render/terminal_render.py`: 1280x720, 30 fps; scenes rendered frame by frame through
  `frame_at()`; `post()` applies the CRT look; the disk intro is the `DISK` timeline with
  `draw_hardware()` (console, zoom into `SCREEN = (352, 72, 928, 396)`) and `draw_desktop()`.
- Picture panels: `"image": {"src", "label"}` → `panel_image()` → `dither()` mask of
  `PANEL_W x PANEL_H = 300 x 220`, drawn by `draw_image()` with a 62%-recovered load-in.
- Audio: `terminal_audio.make_audio()` lays the bed, per-scene cues (`disk_cues`), voice; the
  mixer asserts the voice track is not silent.
- Voice lines: one narration line = one `seg`; scene length follows the processed voice.
- Python from the Chatterbox venv (numpy, pillow, scipy); ffmpeg on PATH. No cv2.

## Approaches (picked: A)
- **A. Extend the renderer (picked by the user).** New HOOK scene type and video panels inside
  `terminal_render.py`; the pull-back is drawn frame by frame, so it is smooth and clips get the
  theme's treatment. Biggest renderer change since the amber look.
- B. Composite afterwards with ffmpeg overlays: less code, but the zoom-out becomes a rough scale
  animation and clips cannot be dithered to match. Rejected: clips would look pasted on.
- C. Build the whole video in Blender with the terminal as a monitor texture: throws away the
  working renderer. Rejected.

## Design

### scenes.json
```json
{"seg": 1, "type": "HOOK",
 "hook": {"clip": "clips/hook.mp4", "cam": "CAM 03 // TEST 094", "sub": "SCP-094 :: ROOM 094",
          "status": "TETHER: 2.1 M LEFT", "reconstruction": true, "window": "CAM 03 // ROOM 094"}},
{"type": "DISK", "disk": {...}},            // unchanged keys; detects the HOOK before it
...
{"seg": 4, "image": {"src": "clips/door.mp4", "label": "CAM 04 // DOOR"}, ...}
```
- `hook.clip` (required): footage in the topic folder, any size; scaled to fill 1280x720.
- `cam`, `sub`, `status` (optional) drive the readout; `reconstruction` adds the tag.
- `window`: title of the terminal window the footage shrinks into (default: `cam`).
- `seg` is optional: a voiced hook line plays over the full-screen part (house rule: the line
  itself stays factual even when the footage is a reconstruction).
- Video panel: same `image` key; a `.mp4/.mov/.webm/.mkv` `src` makes it a video panel.

### HOOK timeline (seconds; constants `HOOK` like `DISK`)
1. `0 → full_end`: full-screen clip, real colours slightly desaturated, grain, vignette, slight
   blur (a camera, not a CRT: same branch as the disk hardware view in `post()`). Readout on top:
   cam name + sub-line top-left, red `● REC` top-right (blinking), redacted date `█/█/20█` and a
   running timecode, optional red status box, optional `RECONSTRUCTION` tag. `full_end` =
   max(clip-driven minimum ~4 s, voice end + 0.6 s).
2. `full_end → +1.2 s` **pull-back 1**: the frame shrinks into the terminal's content window
   (chrome from `chrome()`, window titled `hook.window`), cross-fading from colour to the amber
   dithered look as it lands; CRT effects fade in. Static flick at the start.
3. `+1.2 → +2.4 s` **pull-back 2**: the whole terminal frame shrinks into `SCREEN` on the console
   drawn by `draw_hardware()` (the exact reverse of the disk intro's zoom), camera look returns.
4. End of the HOOK scene = the console view, screen showing the terminal with the live feed.

### DISK after a HOOK
- Starts at console level (no tilt from the hand); the hand and floppy enter from below.
- The monitor's screen is already on and shows the terminal with the live-feed window (shrunk
  render of the terminal frame), not a dark screen; no CRT power-on line.
- The zoom into the screen lands on the desktop; the mount/loading dialogs, disk icon and file
  window open over the dimmed live-feed window. Rest of the timeline unchanged.
- Without a HOOK before it, DISK behaves exactly as now.

### Video panels
- Decode once per scene with ffmpeg to raw greyscale frames at panel size (`-vf scale,format=gray`,
  piped), loop to the scene length, then `dither()` each frame (same Bayer + pixel grid; dither noise
  seeded per frame so it shimmers slightly like the static).
- Load-in: the first ~1 s uses the existing band-by-band load, then the panel plays live; a few
  rows per second shift sideways (the existing corrupted-row effect, lighter).
- Label under the panel: `[LIVE FEED — SIGNAL nn%]` instead of `[CORRUPTED — nn% RECOVERED]`.
- Memory: 300x220 grey x 30 fps x ~20 s ≈ 40 MB per panel: fine; decode per scene, not globally.

### Panel readout and CAM FEED scene
- Panel readout: `● REC` (red, blinks at 1 Hz) top-left inside the clip, timecode bottom-right,
  pixel font 18 px; stills keep their current look.
- CAM FEED: `{"seg": n, "type": "CAM FEED", "feed": {"clip", "cam", "status", "reconstruction"},
  "events": [...]}`. The clip is cover-fitted to the content window and dithered on the theme's pixel
  grid in the body colour (`g`); the readout is drawn in theme colours (REC in red); events default
  to `y0` ≈ 470 so they sit on a dark band over the bottom of the footage. Timing like any voiced
  scene. Invented footage gets the `RECONSTRUCTION` tag here too.

### Audio (`terminal_audio.py`)
- `hook_cues`: low room tone + camera hum under the full-screen part (the bed starts quieter, as in
  the disk intro), static bursts at both pull-backs, a soft relay click when the terminal appears.
- Voice for a voiced HOOK goes through the same path as other scenes (`voice_audio`, `voice_at`).

### Clips (production, per topic, documented in the skill)
- Built in Blender via the user's Blender MCP: one simple low-poly grey room per topic, fixed
  cameras, flat-shaded mannequins where people are needed. Rendered to `videos/<topic>/clips/`:
  hook at 1280x720, panel clips at 640x480 or smaller; 30 fps; 3-8 s; loopable where possible.
- The `.blend` file is saved next to the clips so shots can be re-rendered.
- Any other footage the user owns works too; never game, wiki or third-party footage.

### Skill and style guide (universal)
- `.claude/skills/terminal-explainer/SKILL.md` + `styles/video/corrupted-terminal.md`: describe the
  pipeline for any source. Move to topic level (`references/sources.md`, a "Topic rules" section):
  "lore only, no mechanics", the CC BY-SA 4.0 + game © credits, the built-in larva hint. The White
  Knuckle topics get that section written for them. Generic credits pattern: FAN-MADE, source +
  author + license, optional rights line.
- New sections: the hook rule (goal 4), HOOK/video-panel keys in `references/scenes-json.md`,
  making clips in Blender.
- Template `videos/_template`: add `clips/` and the "Topic rules" section.

### First use
SCP-094 v2: add a HOOK (invented, tagged RECONSTRUCTION: a tethered guard steps onto the floor while
the sphere emits speech and stops at the end of the tether: built from "tethers", "sounds draw a
small percentage of people"), video panels (sphere close-up on the description, door on the
enclosure) and two CAM FEED scenes (wide room on the sound-source scene, top-down on the personnel
scene). A short factual hook line is added as narration line 1 (the other lines shift by one).

## Verification
- `info` output for every existing topic unchanged.
- Stills of the hook at full, mid pull-back 1, mid pull-back 2, and of a video panel scene.
- Full SCP-094 v2 render passes the skill's checks (voice-line count, stream durations, -16 LUFS,
  TP < -1 dB). The user judges motion and sound by eye and ear.

## Calls made by Claude (correct any)
- RECONSTRUCTION tag on invented hooks (proposed, not explicitly confirmed).
- Hook voice line stays factual even over reconstructed footage.
- Disk after a hook starts at console level, screen already on, no power-on line.
- Video panels use the same `image` key, detected by file extension.
- No captions, quote strip or vertical in this round.
- Blender clip sizes and lengths as above.

## Left to the builder
Exact easing and pixel sizes of the pull-backs, readout layout details, cue levels, how many rows
glitch per second, file naming inside `clips/`.
