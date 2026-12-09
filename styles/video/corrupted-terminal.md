# Video style: Corrupted Terminal (digital lost file)

Concept: the viewer is reading files off a failing maintenance terminal deep inside a facility.
The horror is quiet and clinical: missing data, corrupted entries, access denied. No gore on screen.

## Frame (theme "amber", the default; set "theme" in scenes.json)
Look reference: an amber CRT operating system in a dark room (the user's screenshots, 2026-12-08).
Borrow the aesthetic only; never the game's own name, logo, icons or art.
- 1280x720, 30 fps, H.264 (crf 18 per scene, final re-encode crf ~26), AAC 160k.
- CRT look: slight barrel curvature, scanlines every 3rd row, soft glow, film grain, faint rolling
  refresh band, vignette, small brightness flicker, grimy mottled brown screen texture.
- Pixel text: everything is drawn crisp (no anti-aliasing) and shown at half resolution, so each
  pixel is a 2x2 block. Keep text ≥ 18px or it breaks up.
- Top bar: a boxed bar, header left and right (bold 22px), "[T+<seconds>]" in the middle.
- Content window: double border with a hatched band, title bar with an X on the left and the file
  name right-aligned (scene "window", default: the part of "page" before " :: ").
  Content sits 50px lower than its scenes.json y (y0 100-130 → first line at ~150-180).
- Image panel: its own small window titled with the image label, dithered on the pixel grid.
- Bottom status line (20px, dim): "<file> :: PAGE nn / <section>" ... "SIGNAL ▮▮▯▯▯ 41%" (jitters).
- Margins: text starts x=70, line step 42-48px.
- Theme "green" is the first look: green phosphor, plain status lines, no window, smooth text.

## Palette (amber theme; the scenes.json colour keys are the same in both themes)
| key | role | RGB |
|---|---|---|
| g | body text | 255,160,40 |
| dim | labels, status line | 150,92,32 |
| white | emphasis, headers, window titles | 255,212,120 |
| amber | warnings, quotes from notes (highlight) | 255,236,120 |
| red | errors, alerts, ACCESS DENIED | 240,82,72 |
| (screen) | background, mottled | 46,26,12 |

## Type
- Monospace only (DejaVu Sans Mono, else Cascadia Mono; needs λ and block glyphs █▓▒░). Bold for headers.
- Body 26px, tables 28px, big title 150px, SIGNAL LOST 90px.
- UPPERCASE. Field rows use leader dots:  "DICTATED BY ... DR. TRISHA MACGORY"
- Max ~52 characters per line next to an image panel, ~75 without.

## Text behaviour
- Lines type on one after another (45-55 chars/sec, slower 26-35 for ominous lines), block cursor while typing,
  blinking cursor when idle.
- Corrupted text: replace characters with █▓▒░#%&@ that change every few frames, in red.
- Blinking lines for alerts. Brief horizontal-slice glitch + RGB split when an important line appears.
- Scene changes: 0.25s static burst out and in.

## Scene types (reusable)
-1. HOOK (optional opener, voiced) — full-screen grey CCTV footage (our own Blender clip) with a camera
   readout: blinking REC top-right, camera name + sub-line top-left, redacted date + running timecode,
   optional red status box. It pulls back twice (onto the terminal window, then the console) into the DISK.
   RECONSTRUCTION rule: a hook that recreates an event the text describes needs no tag; an invented one
   shows a red RECONSTRUCTION tag under REC. The voiced hook line stays factual.
0. DISK (intro, unvoiced) — first-person: a gloved hand brings a generic 3.5" floppy up (camera tilts up
   with it) and pushes it into a console drive, LED
   red→green, zoom into the dark screen, CRT power-on line, "NEW DISK DETECTED. LOADING.." dialog with
   a hatched progress bar, "DISK MOUNTED ON DESKTOP." + OK, disk icon on the desktop, double-click,
   file window, double-click the file. Hardware is our own simple drawing (3x pixelated, no CRT
   effects); sounds: slide, clunk, drive motor + seeks, mouse clicks. Modelled on the user's game
   recording (2026-12-08); timing only, no game assets.
1. BOOT — archive search, "1 MATCH FOUND", progress bar, damaged-sector warning.
2. TITLE — red classification line, giant designation (e.g. λ-0331) with glitch, subtitle.
3. DATA PAGE — "FILE <name> :: PAGE nn", field rows, optional corrupted image panel on the right
   (dithered picture, "IMAGE DATA CORRUPTED — nn% RECOVERED"). The picture comes from
   videos/<topic>/images/ ("image": {"src", "label"} in scenes.json) and must be the user's own or
   generic; without one, the built-in larva silhouette (only if the topic's rules allow it). Never use the game's art.
   Video panel: a `.mp4/.mov/.webm/.mkv` `src` plays looping footage instead, labelled
   "[LIVE FEED — SIGNAL nn%]", with REC top-left and a timecode bottom-right added automatically.
4. TABLE — designations / lists; last row corrupted + "[ERROR: CORRUPTED SEGMENT]".
5. DIRECTIVE — amber header ">> STANDING ORDER // ...", rules, red blinking consequence.
6. FRAGMENT — scanned note; one short amber quote (under ~15 words), then "> ANALYSIS:" in our own words.
7. LOG ENTRY — "DETAINMENT RECORD — DAY nnn" header + 3-5 short summary lines (for long record sets).
8. ENDING — "> OPEN FILE: ..." → "ACCESS DENIED" → crash glitch → "SIGNAL LOST".
9. CAM FEED (2-3 per video, for moments where the footage matters more than the text) — CCTV clip fills the
   content window with the same readout; the text sits on a dark band at the bottom (y0 470), 2-3 short lines.
   Staged or rendered footage showing people or events gets `"reconstruction": true` (RECONSTRUCTION tag), as on hooks.
10. CREDITS — dim, centred: "FAN-MADE", source + license, optional rights line (from the topic's sources.md).

## Timing with voice-over
- One narration line = one scene = one voice file (seg01.wav ...).
- Scene length = voice length + 0.8-1.2s. On-screen text finishes typing before the voice line ends.
- On-screen text is a terse "file" version of what the voice says, not a transcript.

## Sound bed (synthesised, tools/render/terminal_audio.py)
- 50 Hz mains hum + harmonics, low 41 Hz drone with slow wobble, faint hiss.
- Soft key click per typed character, 1250 Hz beep on file open, two 440 Hz beeps for warnings,
  alternating 720/520 Hz alarm for alerts, static bursts on glitches/transitions,
  1 kHz flatline under SIGNAL LOST; everything drops out at SIGNAL LOST.
- Voice sits on top: duck the bed ~6 dB while the voice speaks.

## Content rules
- Facts only from the topic's references/. Unknowns are shown as "DATA UNAVAILABLE", never invented.
- Paraphrase; at most one short direct quote per source document.
- Credit line in the video end card and in the description (see references/sources.md).
