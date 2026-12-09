# CCTV Hook + Video Panels Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional CCTV HOOK opening (full-screen footage → pull back into the terminal → pull back to the console → disk intro), looping video clips with a camera readout in the picture panel, a full-window CAM FEED scene, make the terminal-explainer skill topic-neutral, and ship SCP-094 v2 with them.

**Architecture:** Everything stays in `tools/render/terminal_render.py` (drawing/timeline) and `tools/render/terminal_audio.py` (cues), following the existing `DISK` pattern: a timeline dict of constants, a `draw_*` function per view, a branch in `frame_at()`/`post()`. Clips are decoded once per scene through an ffmpeg pipe into greyscale numpy frames. New behaviour only triggers from new scenes.json keys.

**Tech Stack:** Python 3.11 from `tools\tts\chatterbox\.venv` (numpy, pillow, scipy), ffmpeg 8 on PATH, Blender via the Blender MCP for clips.

**Spec:** `docs/superpowers/specs/2026-12-09-terminal-hook-and-video-panels-design.md`

## Global Constraints
- 1280x720, 30 fps (`W, H, FPS`); panel `PANEL_W x PANEL_H = 300 x 220`; `SCREEN = (352, 72, 928, 396)`.
- No new dependencies: no OpenCV, no pytest. Tests are plain-assert scripts run with the venv python.
- Existing topics (λ-0331, mass, lambda-periphery, periphery, scp-094) render with unchanged `info` output.
- Clips: our own Blender renders or user-owned footage only; never game art, wiki images or third-party footage.
- An invented hook shows `RECONSTRUCTION` in the camera readout; the voiced hook line stays factual.
- Video panel = the existing `image` key with a `.mp4/.mov/.webm/.mkv` `src`.
- The project is not a git repo: no commit steps. Each task ends with its test script passing.
- Run Python as `tools\tts\chatterbox\.venv\Scripts\python.exe -W ignore ...` with `PYTHONIOENCODING=utf-8`.

## Review Focus
- A clip shorter than its scene: loops seamlessly, no index error at the last frame (Task 2 `test_clip_loops`).
- A clip path that doesn't exist: render stops with the missing path, like images (Tasks 2 and 3 `test_missing_clip_exits`).
- Portrait or odd-sized source footage: the hook fills the frame (cover-crop), panels letterbox (Task 2 `test_odd_aspect`, Task 3 `test_hook_frame_shapes`).
- A HOOK without a `seg`: timing falls back to a fixed full-screen length (Task 3 `test_hook_unvoiced_duration`).
- A DISK with no HOOK before it, and a HOOK followed by no DISK: both still render (Task 1 baseline + Task 4 `test_disk_without_hook_unchanged`, Task 3 `test_hook_alone`).

---

### Task 1: Baseline and test harness

**Files:**
- Create: `tools/render/test_render.py`
- Create: `tools/render/test_baseline_info.txt`

**Interfaces:**
- Produces: `test_render.py` with helpers `make_topic(tmp: Path, scenes: dict, clips: dict[str, tuple[int,int,float]]) -> Path` (writes `narration/scenes.json`, makes ffmpeg `testsrc2` clips of given w, h, seconds under `clips/`, copies `videos/scp-094/voices/seg01.wav` as `voices/seg01.wav`), `info_lines(topic_name) -> list[str]`, and a `__main__` that runs every `test_*` function and prints `N passed`.

- [ ] **Step 1:** Generate the baseline: for each existing topic run `terminal_render.py <topic> info`, concatenate under a `== <topic>` header into `test_baseline_info.txt`.
- [ ] **Step 2:** Write `test_existing_topics_unchanged()`: re-runs `info` for every topic in the baseline and asserts the lines equal the baseline.
- [ ] **Step 3:** Run `python tools/render/test_render.py` → `1 passed`.

### Task 2: Video panels

**Files:**
- Modify: `tools/render/terminal_render.py` (`panel_image` area ~L251, `load_scenes` image branch ~L149-160, `draw_image` ~L352-382)
- Test: `tools/render/test_render.py`

**Interfaces:**
- Produces:
  - `VIDEO_EXT = ('.mp4', '.mov', '.webm', '.mkv')`
  - `load_clip(path: Path, w: int, h: int, fit: str) -> np.ndarray` → uint8 `(n, h, w)` greyscale at the clip's frames resampled to `FPS`; `fit='contain'` letterboxes on black (8), `fit='cover'` scales and centre-crops. ffmpeg: `-i path -vf fps=30,scale=...,format=gray -f rawvideo -`. `sys.exit('<scene>: clip not found: <path>')` handled by the caller.
  - `panel_video(path: Path) -> np.ndarray` → uint8 `(n, PANEL_H, PANEL_W)` 0/1 masks: `load_clip(..., 'contain')`, autocontrast per clip (1% cutoff), `GaussianBlur(1)`, then `dither()` with the noise seed varied per frame (add a `seed: int = 3` parameter to `dither`, default keeps stills identical).
  - Image events gain `frames` (the mask stack) instead of `spec` for videos; `draw_image` picks `frames[int((t - e['t']) * FPS) % len(frames)]`.
- Behaviour: first 1.0 s uses the existing band load-in on the current frame; after it, full frame shows, with rows shifted on ~2 random 6-row bands per frame at probability 0.1. Label `[LIVE FEED — SIGNAL nn%]` (nn = existing jittering signal value) instead of `[CORRUPTED — nn% RECOVERED]`.
- Readout (video panels only), via `draw_cam_readout(d, box, t, offset, rec_only=True)` defined here and reused by Tasks 3 and 4b: `● REC` red top-left inside the clip, blinking at 1 Hz (`int(t) % 2 == 0` on); timecode bottom-right `HH:MM:SS` = `14:02:17` + scene offset + t; font 18, drawn over a 1-px dark outline so it reads on bright footage.

- [ ] **Step 1: Write failing tests**
```python
def test_clip_loops():        # 1 s clip in a 6 s scene
    fr = R.panel_video(clip_1s)
    assert fr.shape[1:] == (R.PANEL_H, R.PANEL_W) and 28 <= len(fr) <= 32
    assert set(np.unique(fr)) <= {0, 1}
    # frame_at at t = 5.9 s renders without error
def test_odd_aspect():        # 360x640 portrait clip
    assert R.load_clip(portrait, 300, 220, 'contain').shape[1:] == (220, 300)
    assert R.load_clip(portrait, 1280, 720, 'cover').shape[1:] == (720, 1280)
def test_missing_clip_exits(): # scenes.json image src clips/nope.mp4 → SystemExit mentioning 'nope.mp4'
def test_still_panel_unchanged(): # panel_image(sphere.png) equals the pre-change mask (hash saved in Step 1)
def test_panel_readout():     # video panel frame at t=2.2 (REC on): red pixels (R>200, G<110) exist inside the panel box;
                              # at t=3.2 (REC off) fewer red pixels than at 2.2
```
- [ ] **Step 2:** Run → the four new tests fail (`AttributeError: panel_video`).
- [ ] **Step 3:** Implement `load_clip`, `panel_video`, the `dither` seed parameter, the `load_scenes` extension branch and the `draw_image` video path.
- [ ] **Step 4:** Run → all pass, including `test_existing_topics_unchanged`.

### Task 3: HOOK scene

**Files:**
- Modify: `tools/render/terminal_render.py` (new section after the disk intro; `load_scenes`, `post`, `frame_at`)
- Test: `tools/render/test_render.py`

**Interfaces:**
- Consumes: `load_clip` (Task 2), `chrome`, `draw_hardware`, `SCREEN`, `smooth`.
- Produces:
  - `HOOK = dict(min_full=4.0, tail=0.6, pull1=1.2, pull2=1.2)`; per scene `s['hook'] = dict(clip=<(n,720,1280) uint8 grey>, colour=<(n,720,1280,3) uint8>, cam, sub, status, recon: bool, window, full_end: float)`.
  - `full_end = max(HOOK['min_full'], VOICE_AT + vlen + HOOK['tail'])` (unvoiced: `min_full`); `s['dur'] = full_end + pull1 + pull2`.
  - Colour decode: `load_clip` gets a `gray: bool = True` parameter; `False` returns `(n, h, w, 3)` rgb24.
  - `draw_hook(scene, t) -> PIL.Image` (W x H):
    - `t < full_end`: clip frame (desaturated 30%, cover-fit) + `draw_readout()` (full-screen variant; shares the REC/timecode logic of Task 2's `draw_cam_readout`): cam + sub top-left (bold 26 / 20, white with 2 px black outline), `● REC` red top-right blinking at 1 Hz, `█/█/20█  HH:MM:SS` bottom-left (timecode starts 14:02:17 and runs), red status box bottom-right if `status`, `RECONSTRUCTION` in a red-outlined box under REC if `recon`.
    - pull-back 1 (`u = smooth((t - full_end) / pull1)`): render the terminal frame = `chrome(scene)` with the clip's current frame converted to amber dither filling the content window (window title `hook.window`), then composite the camera-look clip frame scaled from full frame `(0,0,W,H)` to the content window box `(37, 143, W-37, H-65)`, blending colour → amber by `u`.
    - pull-back 2 (`v = smooth((t - full_end - pull1) / pull2)`): `draw_hardware` console view (no floppy, tilt 0) with the finished terminal frame pasted into `SCREEN`, viewed through a zoom box going from `SCREEN` to `(0,0,W,H)` (the reverse of the disk zoom).
  - `post()`: hook scenes use the camera branch (grain + vignette, no CRT) except during pull-back 1, where the CRT effects fade in by `u` on the terminal part.
  - `frame_at`: `if 'hook' in scene: return post(draw_hook(scene, t), scene, t, frame)`.

- [ ] **Step 1: Write failing tests**
```python
def test_hook_unvoiced_duration():  # HOOK without seg, 6 s clip
    s = scene_of(topic, 'HOOK'); assert abs(s['dur'] - (4.0 + 1.2 + 1.2)) < 1e-6
def test_hook_voiced_duration():    # HOOK with seg 1 (seg01.wav copy)
    assert abs(s['hook']['full_end'] - max(4.0, R.VOICE_AT + vlen + 0.6)) < 1e-6
def test_hook_frame_shapes():       # portrait clip; frames at 0.5, full_end+0.6, full_end+1.8, dur-0.05
    for t in ts: assert R.frame_at(s, t, 0).shape == (720, 1280, 3)
def test_hook_pullback_changes():   # mean abs diff between t=0.5 and t=dur-0.05 frames > 10
def test_hook_alone():              # scenes = [HOOK, one text scene] renders a still of each
def test_missing_clip_exits():      # extend: hook.clip missing → SystemExit naming the file
```
- [ ] **Step 2:** Run → fail.
- [ ] **Step 3:** Implement `HOOK`, `load_scenes` hook branch, `draw_readout`, `draw_hook`, `post`/`frame_at` branches.
- [ ] **Step 4:** Run → pass. Then render stills `s1@0.5`, `s1@<mid pull1>`, `s1@<mid pull2>` of the fixture topic and look at them.

### Task 4: DISK after a HOOK

**Files:**
- Modify: `tools/render/terminal_render.py` (`load_scenes` disk branch, `draw_hardware`, `post`, `DISK` users)

**Interfaces:**
- Consumes: `s['hook']` and `draw_hook`'s terminal-frame helper from Task 3 (expose it as `hook_terminal(scene, t) -> PIL.Image`, the amber terminal with the live feed window).
- Produces: `s['disk']['after'] = <the HOOK scene dict>` when the previous scene is a HOOK; otherwise key absent.
- Behaviour when `after` is set: `draw_hardware` uses `cy = 0` throughout (no tilt; hand and floppy rise from below the frame as now), the screen rect shows `hook_terminal(prev, prev_dur + t)` shrunk into `SCREEN`; `post` skips the black fade-in and the CRT power-on line; `draw_desktop` draws `hook_terminal` dimmed to 35% as the background before the dialogs.

- [ ] **Step 1: Write failing tests**
```python
def test_disk_after_hook_not_black():   # fixture [HOOK, DISK]: frame_at(disk, 0.1).mean() > 20
def test_disk_without_hook_unchanged(): # fixture [DISK]: frame_at(disk, 0.1) equal to pre-change frame (hash saved first)
```
- [ ] **Step 2:** Run → fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run → pass; still of the DISK scene at 0.1 s and at `DISK['load0'] + 0.5` of the fixture.

### Task 4b: CAM FEED scene

**Files:**
- Modify: `tools/render/terminal_render.py` (`load_scenes`, `draw_text_layer`)
- Test: `tools/render/test_render.py`

**Interfaces:**
- Consumes: `load_clip` (Task 2), `draw_cam_readout` (Task 2), `dither` pattern.
- Produces:
  - scenes.json `"feed": {"clip", "cam", "status", "reconstruction"}`; `s['feed'] = dict(masks=<(n, FH, FW) 0/1>, cam, status, recon)`; window title defaults to `cam`; `y0` defaults to 470 when `feed` is set.
  - `FEED_BOX = (37, 143, W - 37, H - 65)` (the content window's inside); `FW, FH` its size. Masks: `load_clip(path, FW, FH, 'cover')` → autocontrast → `dither_to(a: np.ndarray, p: int, seed: int) -> np.ndarray` (generalise `dither` to any size: `dither(im)` becomes a thin wrapper so stills are unchanged).
  - `draw_text_layer`: when `feed`, paste the current mask (lit = `COL['g']`, unlit = black) into `FEED_BOX` before events; draw a black band `(FEED_BOX[0], 455+CONTENT_DY-10, FEED_BOX[2], FEED_BOX[3])` at 70% opacity under the events; `draw_cam_readout(d, FEED_BOX, t, offset, rec_only=False)` adds the red status box top-right and `RECONSTRUCTION` when set.
  - Timing: like any voiced scene (`seg`), no load-in.

- [ ] **Step 1: Write failing tests**
```python
def test_feed_fills_window():  # fixture scene with feed (testsrc2 clip), 1 event
    f = R.frame_at(s, 1.0, 0); x0, y0, x1, y1 = R.FEED_BOX
    assert (f[y0+20:y0+200, x0+20:x1-20].std()) > 15        # footage, not flat background
def test_feed_text_on_band():  # the event's text row is drawn (bright pixels at y ≈ 470+CONTENT_DY)
def test_feed_recon_tag():     # recon True vs False: frames differ in the top-right readout area
```
- [ ] **Step 2:** Run → fail. **Step 3:** Implement. **Step 4:** Run → pass, plus `test_existing_topics_unchanged`; look at a still.

### Task 5: Hook audio

**Files:**
- Modify: `tools/render/terminal_audio.py` (`make_audio`, new `hook_cues`)

**Interfaces:**
- Consumes: `s['hook']['full_end']`, `HOOK` values via `s['hook']` (add `pull1`, `pull2` into `s['hook']` in Task 3 so audio needs no import).
- Produces: `hook_cues(sfx, h, off)`: room tone `bp(noise, 80, 600) * 0.03` under `0 → full_end`; `static(0.3, 0.35)` at `full_end` and at `full_end + pull1`; `click() * 2` at `full_end + pull1 * 0.8` (relay as the terminal lands). In `make_audio`, the bed `cut` is 0.4 from the hook's start to the end of the following DISK's `on` time; a disk after a hook gets no CRT power-on thump/static (skip those two lines when `'after' in s['disk']`).

- [ ] **Step 1: Write failing test**
```python
def test_hook_audio():  # fixture [HOOK seg1, DISK, text seg?]: make_audio to tmp wav
    # RMS in 0.2 s windows around full_end and full_end+pull1 > 2x RMS of the 0.2 s before
```
- [ ] **Step 2:** Run → fail. **Step 3:** Implement. **Step 4:** Run → pass.

### Task 6: Universal skill, style guide and template

**Files:**
- Modify: `.claude/skills/terminal-explainer/SKILL.md`, `.claude/skills/terminal-explainer/references/scenes-json.md`, `styles/video/corrupted-terminal.md`, `videos/_template/references/sources.md`
- Modify: `references/sources.md` of λ-0331, mass, lambda-periphery, periphery, scp-094 (add "Topic rules")
- Create: `videos/_template/clips/` (empty, with `.gitkeep`)

**Content decisions:**
- SKILL.md description: "explainer videos about any written source (game lore, SCP files, ...)"; step 1 "New topic" adds: write a `## Topic rules` section in `sources.md` (license, credit line, what to leave out).
- Move to the White Knuckle topics' Topic rules: "lore only, no game mechanics" (with the wiki-section guidance), CC BY-SA 4.0 + game © credit line, "the built-in larva is for grub topics". SCP-094: CC BY-SA 3.0 credit line, no invented events except a tagged hook.
- New SKILL.md sections: "Hook" (the rule: recreate a written event as closely as the text allows; else invent from the sources' facts and set `reconstruction: true`; the hook line stays factual), "Clips" (Blender: one low-poly grey room per topic, fixed cameras, flat mannequins; hook 1280x720, panels ≤ 640x480, 30 fps, 3-8 s, loopable; save the `.blend` in `clips/`; footage must be our own or the user's).
- scenes-json.md: `hook` and `feed` keys tables, video panel note (readout is automatic), the HOOK → DISK pattern.
- corrupted-terminal.md: scene types "-1. HOOK" and "CAM FEED" (2-3 per video, for moments where the footage matters more than the text), the readout layout, video panels under DATA PAGE, the RECONSTRUCTION rule.

- [ ] **Step 1:** Edit the files. **Step 2:** `grep -n "White Knuckle\|game mechanics\|DreadXP" .claude/skills/terminal-explainer/SKILL.md` → only an example mention remains. **Step 3:** `test_existing_topics_unchanged` still passes.

### Task 7: SCP-094 clips in Blender

**Files:**
- Create: `videos/scp-094/clips/room094.blend`, `hook.mp4`, `room.mp4`, `door.mp4`, `top.mp4`, `sphere.mp4`

**Content (from the wiki facts in `videos/scp-094/references/sources.md`):** 20 m x 20 m grey room; raised platform; 3 m steel-framed glass cube in the centre with one door; matte black sphere 1.63 m diameter floating 3 m up inside it (no support); wall anchors with yellow tether lines; red floor safety line at the edge of the floor; flat-shaded mannequins in navy coveralls with harnesses; one guard holding a rifle shape.
- `hook.mp4` (1280x720, ~6 s, RECONSTRUCTION): high corner camera; a tethered mannequin walks from the wall toward the cube and stops as the tether goes taut, short of the cube.
- `room.mp4` (CAM 01, wide, slow push-in), `top.mp4` (CAM 02, top-down on the cube, a tethered mannequin crossing): 1280x720 (they fill the CAM FEED window), 6-10 s.
- `door.mp4` (CAM 04, the cube door, static with a guard), `sphere.mp4` (CAM 03, close on the sphere in the cube, very slow push-in): 640x480, 4-6 s, loopable (static camera or seamless move).
- Eevee/Workbench, flat lighting, 30 fps, H.264. Check each with Blender MCP `look` before rendering; keep the `.blend`.

- [ ] **Step 1:** `get_addon_status`, `get_scene_info`. **Step 2:** Build the set; `look` from each camera. **Step 3:** Animate the hook mannequin and tether. **Step 4:** Render the four clips; `ffprobe` each: size, 30 fps, duration in range.

### Task 8: SCP-094 v2

**Files:**
- Modify: `videos/scp-094/narration/narration.txt`, `videos/scp-094/narration/scenes.json`; rename `videos/scp-094/voices/seg01..13.wav` → `seg02..14.wav`
- Output: `videos/scp-094/result/scp-094-v2.mp4`

- [ ] **Step 1:** Insert narration line 1 (factual hook, 6-12 words, e.g. "Anything that goes in is gone. It is still growing."). Rename `seg13→seg14` down to `seg01→seg02` (highest first), bump every `"seg"` in scenes.json by one.
- [ ] **Step 2:** `make_voice.ps1 scp-094 --only 1`; no `CHECK` line in its log.
- [ ] **Step 3:** scenes.json: first scene `{"seg": 1, "type": "HOOK", "hook": {"clip": "clips/hook.mp4", "cam": "CAM 03 // TEST 094", "sub": "SCP-094 :: ROOM 094", "status": "TETHER: TAUT", "reconstruction": true, "window": "CAM 03 // ROOM 094"}}`; the DISK scene next; panels: `sphere.mp4` (`CAM 03 // SPHERE`) on the description scene (replaces the still), `door.mp4` (`CAM 04 // DOOR`) on the enclosure DIRECTIVE (lines ≤ 52 chars: trim where needed); CAM FEED: the sound-source scene becomes `"feed": {"clip": "clips/room.mp4", "cam": "CAM 01 // ROOM 094"}` and the personnel DIRECTIVE becomes `"feed": {"clip": "clips/top.mp4", "cam": "CAM 02 // ROOM TOP", "status": "TETHER: SECURED"}`, each keeping 1-2 of its text lines; `"output": "scp-094-v2.mp4"`.
- [ ] **Step 4:** `info`; stills of the hook (3 times), the DISK at 0.1 s, one video panel scene, both CAM FEED scenes; look at them.
- [ ] **Step 5:** `all` in the background; then the skill's checks: `14 voice lines`, stream durations match, ≈ -16 LUFS, TP < -1 dB. Run `test_render.py` one last time.
- [ ] **Step 6:** Add a DONE entry to `notes/HANDOVER.md`; send the MP4.
