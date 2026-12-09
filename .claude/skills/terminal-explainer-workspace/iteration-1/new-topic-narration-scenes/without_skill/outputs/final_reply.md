I set up `videos/hab-07/` from the template. Narration and scenes are written; I didn't make the voice or render anything.

**What's in the folder**
- `references/hab-07-notes.txt` is your wiki capture, and `references/sources.md` has the credit line (wiki, CC BY-SA 4.0).
- `narration/narration.txt` has 10 lines, one per scene. Expect roughly 2 to 2.5 minutes once voiced.
- `narration/scenes.json` has those 10 scenes plus the unvoiced credits card. Output name is `hab-07-v1.mp4`. The top bar reads `SUBSTRUCTURE 9 :: MAINT-TERM 03 / SB02 HABITATION SVCS`.

**The story, scene by scene**
1. BOOT: archive search, 1 match (H07-QRT.abc). Warning that page 02 is missing.
2. TITLE: giant "HAB-07", filed by Supervisor Owen Draycott, SB-02.
3. DATA PAGE (page 1): 212 workers on the lower ring of Substructure 9. On cycle 4417 the scrubbers start venting grey particulate, which the workers called "ash".
4. LOG: two cycles later, 31 residents report knocking inside the walls.
5. MISSING PAGE: page 02 shows corrupted text and "PAGE NOT FOUND / DATA UNAVAILABLE".
6. DIRECTIVE (page 3): cycle 4421, Authority Board seals the block under SAPS-12, full quarantine.
7. TABLE: 188 inside, 24 evacuated, total 212. Drones on all 4 hatches.
8. LOG: food continued for 9 cycles and stopped on cycle 4430. Reason: DATA UNAVAILABLE.
9. FRAGMENT (page 4): the unsigned final entry, quoted. This is the one direct quote.
10. ENDING: block sealed, residents not recorded, "OPEN HATCH 01", "ACCESS DENIED", crash, SIGNAL LOST.

Every fact comes from your notes. Anything the notes don't say shows as DATA UNAVAILABLE or NOT RECORDED.

**Worth checking before you voice it**
- **SAPS-12:** I wrote it as "S A P S twelve" so it gets spelled out. If it should be said as a word, change it to "saps twelve" in line 6.
- **Cycle numbers:** these are spoken as "forty four seventeen", "forty four twenty one" and so on.
- **No image panel:** I left it off every scene. The renderer's panel is hard-coded to the grub silhouette with a "SPECIMEN CAPTURE 0331-01" label, so it would be wrong here.
- **Test-fixture tag:** the first line of the notes says they are a test fixture, not real game lore. If that's left over from the capture, ignore it. If not, double-check the facts before publishing.
- **Voice glitch:** scene 5 (missing page) is set to 1.5x and scene 9 (the quote) to 0.5x, so the quote stays clear.

**When you're ready**
```
powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 hab-07
tools\tts\chatterbox\.venv\Scripts\python.exe tools\render\terminal_render.py hab-07 info
tools\tts\chatterbox\.venv\Scripts\python.exe tools\render\terminal_render.py hab-07 all
```
I loaded `scenes.json` with the renderer's own scene loader to check it, and it parses cleanly.
