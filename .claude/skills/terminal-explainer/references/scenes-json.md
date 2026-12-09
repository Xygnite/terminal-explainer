# scenes.json reference

Read by `load_scenes()` in `tools/render/terminal_render.py`. Working examples:
`videos/λ-0331/narration/scenes.json` (13 voiced scenes + credits) and
`videos/scp-094/narration/scenes.json` (HOOK, DISK, video panels, CAM FEEDs).

## Top level
| key | meaning |
|---|---|
| `output` | file name written to `result/`, e.g. `"lambda-0331-v2.mp4"` |
| `header` | `["left status text", "right status text"]`, e.g. `["SUBSTRUCTURE 17 :: MAINT-TERM 03", "SB03 LAMBDA LABS"]` (the renderer appends `T+seconds` on the right) |
| `theme` | `"amber"` (default: amber CRT OS with windows and pixel text) or `"green"` (first look) |
| `voice_style` | optional, default `"terminal-archivist"` → `styles/voices/<name>.json` "post" FX |
| `scenes` | list, in play order |

## Scene keys
| key | default | meaning |
|---|---|---|
| `seg` | none | narration line number; links `voices/segNN.wav` and times the scene to it. Omit for unvoiced scenes (credits) |
| `type` | `""` | label only (HOOK, DISK, CAM FEED, BOOT, TITLE, DATA PAGE, TABLE, DIRECTIVE, FRAGMENT, LOG ENTRY, ENDING, CREDITS) |
| `page` | `""` | bottom-left status bar text, e.g. `"broodmother.abc :: DETAINMENT RECORD"` |
| `window` | `page` before ` :: ` | amber theme: the content window's title (a file name reads best) |
| `events` | required | the on-screen lines, typed one after another |
| `t0` | 0.3 | seconds before the first line starts |
| `y0` | 110 | y of the first line (text area is roughly 100-550; the amber theme draws content 50px lower, under its window title bar) |
| `dy` | 42 | default line step in px |
| `hold` | 1.8 | unvoiced scenes: seconds held after the last line; ENDING: after SIGNAL LOST |
| `image` | none | corrupted dithered picture panel on the right (keep lines ≤ ~52 chars): `{"src": "images/x.png", "label": "SPECIMEN CAPTURE 0331-01"}`. `src` is relative to the topic folder; without it the built-in larva silhouette is used. `label` defaults to "SPECIMEN CAPTURE". A missing file stops the render with its path. A `src` ending `.mp4/.mov/.webm/.mkv` makes a video panel (looping, greyscale dither, max 640x480 is plenty): REC dot, timecode and `[LIVE FEED — SIGNAL nn%]` are added automatically, nothing to set |
| `hook` | none | opener (first scene; `seg` optional, without it the full-screen part is 4.0 s; see HOOK): `{"clip": "clips/hook.mp4", "cam": "CAM 04 :: ...", "sub": "", "status": "", "reconstruction": false, "window": cam}`. `clip` is required, relative to the topic folder. Full-screen footage while the voice plays (max(4.0, 0.4 + voice + 0.6) s, i.e. voice + 1.0 s), then two 1.2 s pull-backs onto the terminal. Readout: blinking REC, `cam` + `sub`, redacted date and timecode, optional `status` box, `RECONSTRUCTION` tag if `reconstruction`. `events` unused. The clip loops if shorter than the scene: render it at least the hook scene length + 5 s (the following DISK keeps showing the feed) |
| `feed` | none | CAM FEED scene: `{"clip": "clips/x.mp4", "cam": "CAM 02", "status": "", "reconstruction": false}`. The clip fills the content window (dithered grey, theme colour), the text sits on a dark band: `y0` defaults to 470, so keep to 2-3 short lines. `window` defaults to `cam`. Staged footage showing people or events: set `"reconstruction": true`. A missing clip stops the render |
| `crash` | false | ENDING: glitch crash after text and voice, then the `clear` event (SIGNAL LOST) |
| `fade_in` | false | first scene only: fade from black instead of a static burst |
| `credits` | false | no status bars, fade in/out |
| `no_out` | false | no static burst at the end (last scene) |
| `voice_glitch` | 1.0 | multiplies the voice's stutter/dropout/crush-burst rates for this scene |
| `disk` | none | unvoiced 11.3 s intro (first scene, no `events` needed): `{"label": "LAMBDA_ARCHIVE", "files": ["0331-REP.abc", "broodmother.abc"], "open": 0}`. A gloved hand carries a floppy up (camera tilts up from the hand), pushes it into a console drive, LED red→green, zoom into the screen, CRT power-on, "NEW DISK DETECTED. LOADING" + "DISK MOUNTED" dialogs, double-click the disk icon, then the file `files[open]`. Timeline: `DISK` in terminal_render.py; sounds: `disk_cues` in terminal_audio.py. Remove `fade_in` from the BOOT scene that follows, so it gets the static-in |

## Event keys (same as `ev()` in terminal_render.py)
| key | default | meaning |
|---|---|---|
| `text` | required | the line; `"__progress__"` draws a RECOVERING progress bar (then `speed` = its duration in s) |
| `col` | `"g"` | roles, coloured by the theme: `g` body, `dim` labels, `white` headers/emphasis, `amber` warnings/quotes (highlight), `red` errors/alerts |
| `size` | 26 | px; body 26, tables 28, title 150, SIGNAL LOST 90. Amber theme: keep ≥ 18 (pixel text breaks up below) |
| `bold` | false | headers |
| `speed` | 50 | chars/s before fitting to the voice; 0 = appears at once; 26-35 for ominous lines |
| `gap` | 0.2 | pause after the line finishes |
| `wait` | 0 | pause before the line starts |
| `dy` | scene `dy` | step to the next line (use a bigger one for a paragraph break) |
| `x` | 70 | left margin |
| `center` | false | centre horizontally |
| `fx` | none | `corrupt` (█ and &%. flicker as glitch chars, use with red), `blink` (alerts, after typing), `blink_slow`, `title` (jitter on appear) |
| `beep` | none | `hi` file open / header, `warn` two low beeps, `alarm` alternating alarm |
| `glitch` | 0 | 0-1: screen slice/RGB glitch + static when the line appears; use on important lines |
| `clear` | false | ENDING only: clears the screen and shows this line after the crash (`y` sets its row, default 300) |

Timing is fitted after loading: `speed`, `gap` and `wait` are all scaled together so the text
finishes by 85% of the voice line, but never slowed by more than 1.6x. So write speeds as
relative emphasis (slow = ominous), not exact timing.

## Scene type patterns (from λ-0331)

HOOK → DISK: scene 1 `{"seg": 1, "type": "HOOK", "hook": {...}}` (voiced, factual line), scene 2
`{"type": "DISK", "disk": {...}}`. The DISK scene sees the hook before it and starts from the console
view, with no hand-tilt. BOOT after the DISK, as before.

BOOT (first scene with `fade_in`, or second after a DISK intro without it): mount/query lines at speed 80, `"> 2 MATCHES :: ..."` white with `beep: hi`,
`__progress__`, amber integrity warning with `beep: warn, glitch: 0.6`.

TITLE: red bold centred classification line, giant designation (`size 150, bold, center, speed 0,
glitch 1.0, fx title, dy 210`), dim centred subtitle.

DATA PAGE: white bold `"FILE <name> :: PAGE nn"` with `beep: hi, dy: 62`, then field rows
`"SUBJECT ....... VALUE"` (labels padded with leader dots to one column), continuation rows indented
with spaces in `dim` at speed 90. Optional `"image": {...}` panel.

TABLE: header, dim intro line, rows at size 28 / dy 46, last row corrupted
(`"λ-█3█1-█ ...... █&█ █.█"`, red, `fx corrupt, glitch 0.9, speed 30`), then
`"[ERROR: CORRUPTED SEGMENT]"` red blink with `beep: warn`.

DIRECTIVE: amber bold `">> STANDING ORDER // ..."` with `beep: warn`, the rules, red blinking
consequence with `beep: alarm, glitch: 0.7`.

LOG ENTRY: white bold `"DETAINMENT RECORD — DAY nnn"` (`dy 66`), 3-5 short summary lines; red for
deaths/denials, amber for the line that should linger (speed 35). Unknown day: `"DAY ███"` with
`fx: corrupt`. Several short days can share a scene (`"DAY 003 :: ..."` rows).

ENDING (`"crash": true`): `"> END OF RECOVERED DATA."` dim, `"> OPEN FILE: ..."` white,
`"  ACCESS DENIED — ..."` red blink alarm glitch 0.8, then the `clear` event:
`{"text": "SIGNAL LOST", "col": "red", "size": 90, "bold": true, "center": true, "speed": 0,
"clear": true, "fx": "blink_slow", "y": 300}`.

CREDITS (no `seg`, `credits`, `no_out`, `t0 0.5`, `y0 290`, `hold 3.2`): dim centred `speed 0` lines:
`FAN-MADE`, source + license (size 20), optional rights line from the topic's Topic rules (size 22).
