# Handover — video-ai (written 2026-12-07, from a Claude chat session)

## Goal
Fan-made explainer videos about White Knuckle lore (game by Dark Machine Games / DreadXP) in a
"Corrupted Terminal" horror style, with AI voice-over. First topic: λ-0331 (the Grub species and
the Broodmother, λ-0331-A).

## Project layout
See README.md. Key places:
- styles/            look + voice guides (read first): video/corrupted-terminal.md, voices/terminal-archivist.md
- tools/render/      terminal_render.py (frames → scene clips), terminal_audio.py (synth sound bed)
- tools/tts/         make_voice_windows.ps1 (built-in voice), chatterbox/ (install + generator)
- videos/λ-0331/     references/, narration/narration.txt, voices/, build/, result/

## Status
DONE
- 61s silent test clip (on-screen text + synth sound): videos/λ-0331/result/lambda-0331-test-v1.mp4
- 13-line narration for a ~3 min voiced version: videos/λ-0331/narration/narration.txt
  Lines 1-5 = 0331-REP.abc (species, designations, the pact); 6-13 = broodmother.abc (detainment records).
- Chatterbox installer + generator written (NOT yet run): tools/tts/chatterbox/
- Style guides in styles/.

DONE 2026-12-08 (Claude Code session)
- Chatterbox installed in tools\tts\chatterbox\.venv (Python 3.11 from uv/Astral; CUDA torch, GPU works).
  Fixes in install_chatterbox.ps1: finds uv's 3.11 tag; pins setuptools<81 (perth needs pkg_resources).
- Voice: videos/λ-0331/voices/seg01-13.wav (~188 s total). Redo single lines with `--only 3,7`.
- Renderer is data-driven: scenes in videos/<topic>/narration/scenes.json, one per narration line
  ("seg": n) plus an unvoiced CREDITS scene. Typing is fitted to each voice line; voice gets
  band-limit + saturation + short room, bed ducked ~6 dB. Old hard-coded v1 scenes were removed
  (v1 mp4 is kept in result/).
- v2: videos/λ-0331/result/lambda-0331-v2.mp4 (~3:33).

- Voice retuned: cloned from the user's sample.mp3 (styles/voices/terminal-archivist-ref.wav),
  delivery preset B, post-FX matched to sample2.mp3 + "glitch light" (stutter/dropout/crush bursts).
  Tuning tool: tools/tts/chatterbox/tune_voice.py (writes voices/tuning/index.html; serve the project
  with the "files" config in .claude/launch.json to play it in the browser pane).
  Typing clicks now duck ~20 dB under the voice.

NEXT
- Watch v2; tune scenes.json text / voice settings ("voice_glitch" per scene), re-render.
- Image panel takes a per-topic picture + label ("image": {"src": "images/x.png", "label": "..."});
  λ-0331 keeps the built-in larva with label "SPECIMEN CAPTURE 0331-01".
- New default look, theme "amber" (2026-12-08, from the user's screenshots of the game's in-world
  terminal): amber on mottled brown, boxed top bar with [T+] counter, content window with hatched
  double border + X + file-name title, picture panel as its own window, 2x pixel text. Old look:
  "theme": "green". λ-0331 v3 = amber; v2 = green. See styles/video/corrupted-terminal.md.
- v3 (amber, 3:47.6, -15.9 LUFS) rendered. v4 = v3 + disk intro: a "disk" scene ahead of BOOT
  (gloved hand inserts a floppy → mount dialogs → open the file; v5 = slower insert + hand), modelled on the user's recording
  C:\Users\ricon\Videos\2026-12-08 02-20-02.mp4 (reference only). Key "disk" in the skill's scenes-json.md.
- Not done: voice glitches are not synced to on-screen glitches.
- Project skill: .claude/skills/terminal-explainer (the whole workflow for new sessions).
- Optional: package the workflow as a Claude skill.

DONE 2026-12-08 (second topic: the Mass)
- videos/mass: UNCAT-1 "the Mass", with its splinter forms the Face and the Hunter (wiki pages Mass,
  Face, Hunter). 12 voiced scenes + disk intro + credits.
  v1 (4:42) had game mechanics and a voice bug; v2 (3:45, -15.7 LUFS) = lore only, bug fixed.
  The user has v2; not yet reviewed by ear.
- Bug fixed in make_voice_chatterbox.py split_line(): when a line ended on a short sentence, one
  sentence was dropped and the next spoken twice (v1 lines 1, 3, 5, 13). Now asserts word order.
  λ-0331's lines never hit it.
- make_voice now prints "CHECK segNN" when a line is far off ~2.2-2.9 words/s (Chatterbox stall or
  babble; mass line 1 was 47 s of mostly silence). Fix by rewording a sentence: the seed is fixed.
- No image panel in videos/mass (the built-in larva is grub-only); a generic picture from the user
  could go in videos/mass/images/.

## How the renderer works
- Python: the Chatterbox venv (numpy, pillow, scipy) + ffmpeg on PATH. Font: DejaVu Sans Mono if
  installed, else Cascadia Mono (ships with Windows 11).
- From the project root:
    tools\tts\chatterbox\.venv\Scripts\python.exe tools\render\terminal_render.py 0331 info
    ...terminal_render.py 0331 stills s3@end   # → build/stills/
    ...terminal_render.py 0331 render s3 s4    # scene clips → build/
    ...terminal_render.py 0331 all             # clips + audio + join → result/<output from scenes.json>
- scenes.json event keys = ev() args in terminal_render.py (text, col, size, speed, bold, fx, center,
  beep, glitch, gap, dy, wait, clear). Special text "__progress__"; scene flags: image, crash,
  fade_in, credits, no_out, hold, t0, y0.

## Sources and rules
- Wiki: https://whiteknuckle.miraheze.org/wiki/Computer_Documents (+ Grub, Lambda Periphery,
  SAPS/Quotes, Paper Notes pages). Text is CC BY-SA 4.0 (wiki footer). Credit line in references/sources.md.
- Plain HTTP fetching of the wiki is blocked, but pages load fine in the Claude desktop browser pane
  (get_page_text). videos/mass was sourced that way; summaries in its references/sources.md.
- Lore only, no game mechanics (user's rule, 2026-12-08): no speeds, damage, phases, modes, tips.
- 0331-REP.abc: only pages 2 and 19 were available (from search previews). broodmother.abc: full,
  from references/broodmother-abc-wiki-capture.pdf.
- Don't put the game's art or the wiki's images in videos; use generic dithered placeholders.
- Paraphrase; at most one short direct quote per source document. Facts only from references/.

## Environment gotchas
- The Claude chat sandbox and its workspace on this PC had no internet (package installs blocked),
  which is why installs run in your own Windows PowerShell.
- Folder name "λ-0331": fine for Python/Explorer, awkward to type; scripts accept a partial name ("0331").
  Consider renaming to lambda-0331.
- Leftover: C:\Users\ricon\Videos\Lambda-0331 voice (old copy; safe to delete).

## Other options looked at (for reference)
- Gemini Notebook (formerly NotebookLM) Video Overviews with a Custom style: prompts in
  styles/video/gemini-notebook-prompts.md. A web link imports a single page only.
- Local TTS alternatives: Kokoro-82M (light, natural), Piper (tiny, robotic), Orpheus 3B (expressive, big GPU).
  F5-TTS and XTTS v2 weights are non-commercial.

DONE 2026-12-08 (third topic: Lambda Periphery)
- videos/lambda-periphery: 15 voiced scenes + disk intro + credits, v1 5:20, -16.3 LUFS, TP -1.3 dB.
  Sources: wiki Lambda Periphery, Periphery, Substructure 3, Computer Documents (Roach Report, DIVER,
  L-EX-01-C/02-C). User's scope: expedition logs as the core, species highlights only, one LDNA line.
- Voice lines 6 and 7 stalled at first (list-heavy sentences); reworded and redone with --only 6,7.
  One retry hit a transient "CUDA illegal memory access"; a plain re-run worked.
- terminal_render.py final mux: alimiter after loudnorm. One-pass loudnorm let this mix reach
  +0.5 dBTP (raw mix peaked at -0.2). Earlier videos were not re-rendered.

DONE 2026-12-08 (third topic: Peripheries)
- videos/periphery: the Periphery index, one entry per periphery (Delta, Lambda, Rho 2 scenes each;
  Zeta, Kappa, Gamma, Pi 1 each; Iota/Theta/Beta share one; unclassified origins; ending).
  Wiki pages Periphery, Delta/Lambda/Rho Periphery. Discord-sourced facts included, tagged
  "[SRC: UNVERIFIED]" on screen (user's choice). v1: 6:40, -16.0 LUFS, peak -1.1 dB.
- Chatterbox stalled on lines opening with a one-word sentence glued to the next ("Delta. A mostly
  empty void..." / "Pi. The local..."): ~37 s silence. Rewording to "Delta is a ..." fixed both.
- Two Chatterbox jobs at once (another session's videos/lambda-periphery) fill the 8 GB GPU and
  both crawl (5 s/step instead of ~40 steps/s). Run one voice job at a time.

DONE 2026-12-09 (fourth topic: SCP-094, first non-White-Knuckle topic)
- videos/scp-094: 16:9 amber terminal version of the plan in notes/SCP-094-video-handoff.md (the
  vertical CCTV/dossier plan there is not done). Source: scp-wiki page SCP-094 only, wiki facts only,
  no invented incident. 13 voiced scenes + disk intro + credits (CC BY-SA 3.0, no game © line).
  v1 3:29, -15.5 LUFS, TP -1.5 dB. Image panel: our own drawn sphere-in-cube (images/sphere.png).

DONE 2026-12-09 (SCP-094 v2 and the hook / video-panel features)
- New pipeline features: HOOK opener scene (full-screen CCTV clip with readout, two pull-backs onto
  the terminal, hook audio), DISK after a hook, video panels (`image.src` = .mp4 etc., looping with
  REC/timecode), CAM FEED scenes (`feed` key). Keys in .claude/skills/terminal-explainer/references/scenes-json.md.
- videos/scp-094 v2 (scp-094-v2.mp4, v1 untouched): factual hook line "Anything that moves into it is
  gone. Light included. And it is still growing." over the tagged-reconstruction clip (tethered worker
  stops as the tether goes taut), DISK, then the old scenes; sphere/door as video panels, CAM FEED
  scenes for the sounds (room.mp4) and tether (top.mp4). Clips are our own Blender renders
  (clips/build_room094.py). 14 voice lines; voices renamed seg01..13 -> seg02..14, new seg01 only.
- test_baseline_info.txt: only the scp-094 section was regenerated.
- Loudness (re-rendered after the final review fixes): -15.6 LUFS integrated, true peak -1.9 dBFS. hook.mp4 is 15 s
  (hook scene + 5 s) so the DISK after the hook no longer wraps the clip; both CAM FEEDs carry RECONSTRUCTION.

DONE 2026-12-09 (fifth topic: the Superstructure)
- videos/superstructure: RMSS overview + tour of the notable Substructures (3, 14, 17, 7, 12, 9, 10, 8, 5, Violet,
  cavity map / SB1), from wiki pages Superstructure, ITAA, Timeline (via "Second Event"). User's choices: overview +
  tour, Discord-only facts tagged [SRC: UNVERIFIED] on screen, hook = 2005 sealing of the SB3 surface route.
- 18 voice lines (no CHECK warnings), hook + DISK + 17 scenes + credits. v1 6:28, -16.2 LUFS, TP -1.7 dB.
- Clips: clips/build_tunnel.py (tunnel + blast door; hook, CAM FEED "sealed", panels "post" and "tunnel"), all
  RECONSTRUCTION. It imports the helpers from videos/scp-094/clips/build_room094.py instead of copying them.
- Running Blender while Chatterbox generates slows both; render clips after the voice job.
