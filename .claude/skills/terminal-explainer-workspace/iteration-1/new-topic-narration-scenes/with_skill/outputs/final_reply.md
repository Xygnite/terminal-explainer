The `videos\hab-07` topic is ready for voicing. I copied it from `_template` and wrote the narration and scenes. I didn't generate the voice or render anything.

**What's in it**
- `references\hab-07-notes.txt` is your capture. `references\sources.md` has the credit line (White Knuckle Wiki, CC BY-SA 4.0, White Knuckle © Dark Machine Games / DreadXP).
- `narration\narration.txt` has 9 lines, so it will make 9 voice files. That's about 270 words, roughly 2 to 2.5 minutes once voiced:
  1. Boot: the archive search finds one file, page 2 is missing
  2. Title: H07-QRT.abc, filed by Supervisor Owen Draycott, Habitation Services, SB-02
  3. Block profile: 212 workers on the lower ring of Substructure 9. On cycle 4417 the scrubbers start venting grey "ash"
  4. Within two cycles, 31 residents report knocking inside the walls
  5. Page 2 is missing and its contents are unavailable. The record picks up four cycles later
  6. Cycle 4421: sealed by the Authority Board under SAPS-12. 188 people inside, 24 evacuated
  7. Drones on all four hatches. Food deliveries go on for nine cycles, then stop on 4430 with no reason given
  8. The unsigned final entry, the block still sealed and the residents' status not recorded
  9. Ending: the page 2 and residents queries return DATA UNAVAILABLE, then SIGNAL LOST
- `narration\scenes.json` has one scene per line plus the credits card. The output file is `hab-07-v1.mp4` and the header reads `SUBSTRUCTURE 9 :: MAINT-TERM` / `SB02 HABITATION SERVICES`. I set `voice_glitch` per scene: 2.0 on the missing page 2 scene, 1.3 on the knocking scene, 1.5 on the ending, and 0.5 on the boot and the final entry so the quote comes through clean. There's no image panel. A specimen silhouette didn't fit a habitation block.

**Choices to check**
- Everything comes from your notes. Gaps stay gaps: the knocking's source, what page 2 said, and what happened to the residents are all shown as unavailable or not recorded.
- I used only one direct quote: the final entry, "The knocking has stopped. We are not opening it." Everything else is paraphrased.
- Codes are spelled out for the TTS: "H zero seven Q R T dot A B C", "S A P S twelve", "S B zero two", "Substructure Nine". I wrote cycles as "forty four seventeen". If you'd rather hear "four four one seven", tell me and I'll change them.
- The first line of `hab-07-notes.txt` says it's a test fixture with fictional notes, not real game lore. Please make sure it's the right capture before this goes out, because fans will check the facts.
- `sources.md` doesn't have the exact wiki page URL because the capture didn't include it. Add it if you have it.

**I checked:** the renderer's own scene loader reads `scenes.json` without errors, the seg numbers match the 9 narration lines, no on-screen line goes over 75 characters, and the narration has no em dashes or brackets.

**I didn't check:** voice timing. `info` can only fit typing speed once the voice files exist.

**When you're ready**
```
powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 hab-07
tools\tts\chatterbox\.venv\Scripts\python.exe -W ignore tools\render\terminal_render.py hab-07 info
tools\tts\chatterbox\.venv\Scripts\python.exe -W ignore tools\render\terminal_render.py hab-07 all
```
Run `info` before `all`. It flags any scene with too much text for its voice line.
