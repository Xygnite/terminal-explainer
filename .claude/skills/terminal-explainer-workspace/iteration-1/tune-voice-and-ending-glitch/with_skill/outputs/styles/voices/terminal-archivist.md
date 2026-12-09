# Voice style: Terminal Archivist

A calm, low, unhurried narrator reading recovered records. Clinical, never theatrical.
Dread comes from understatement: bad news is delivered flatly.

## Engine settings (Chatterbox) — see terminal-archivist.json
- model "original" (English, supports exaggeration/cfg tuning). "turbo" is faster and supports tags
  like [cough] [chuckle] but those don't fit this voice.
- exaggeration 0.15 (well below the 0.5 default = flatter, less emotional)
- cfg_weight 0.30 (lower = slower, more deliberate pacing)
- temperature 0.5 (steadier), fixed seed 331 (+segment number) so re-runs sound the same
  (preset "E monotone" from tools/tts/chatterbox/tune_voice.py, 2026-12-08: "B flat"
  (exaggeration 0.25, temperature 0.6) still sounded too dramatic/emotional to the user)
- sentence_pause 0.35s: each sentence is generated separately and joined with a short silence;
  sentences under 6 words are glued to the next (Chatterbox babbles on 1-3 word inputs).
- reference: terminal-archivist-ref.wav (13 s, trimmed from the user's sample.mp3).
  Only use your own voice or a clip you have rights to.
- Every Chatterbox output carries Resemble's inaudible PerTh watermark.
Tuning: too fast → lower cfg_weight (0.25-0.3). Too dramatic → lower exaggeration. Mumbling → raise cfg_weight.

## Post-processing (applied at render time, not in the wav) — "post" in terminal-archivist.json
- Matched to the user's sample2.mp3: band 100 Hz-7 kHz, light saturation (drive 1.5), short room 0.15,
  steady low-heavy noise floor 36 dB under the speech.
- "Glitch light": stutter 0.08, dropout 0.10, crush burst 0.05 events per second of speech.
  All knobs are documented in voice_fx() in tools/render/terminal_audio.py.
- Per scene: "voice_glitch" in scenes.json multiplies the glitch rates (0 = clean, 2 = twice as broken).
- Try changes without regenerating: tune_voice.py <topic> --post-only.
- The sound bed is ducked ~6 dB under the voice, typing clicks ~20 dB.

## Writing narration.txt for this voice
- One line = one scene = one voice file. 1-5 short sentences per line; 8-20 seconds spoken.
- Spell codes the way they should be spoken: "lambda zero three three one", "U zero one",
  "S B zero three", "broodmother dot A B C", "Day two hundred sixteen".
- No em dashes or brackets; use commas and full stops for pauses.
- Past tense for records, present tense for standing orders.
- Summarise records in our own words; at most one short direct quote per source.

## Fallback voice
tools/tts/make_voice_windows.ps1 — built-in Windows "Microsoft David" at rate -1. Robotic, instant, no install.
