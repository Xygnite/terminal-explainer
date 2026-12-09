# video-ai

Explainer videos in a "corrupted terminal" style, with AI voice-over.

## Layout
notes/       handover and working notes (start with notes/HANDOVER.md)
styles/      look and voice guides: styles/video/, styles/voices/
tools/
  tts/        voice generators (scripts here; downloaded models in tts/models/)
  render/     terminal video renderer (terminal_render.py) and sound effects (terminal_audio.py)
videos/
  _template/  copy this to start a new topic
  <topic>/
    references/  source material (PDFs, captures) + sources.md with links and credit line
    narration/   narration.txt: one line = one scene = one voice file
    voices/      generated voice files: seg01.wav, seg02.wav, ...
    build/       temporary scene clips (safe to delete)
    result/      finished videos, versioned: <topic>-v1.mp4, -v2.mp4 ...

## Workflow
1. Copy videos/_template to videos/<topic>; put sources in references/.
2. Write narration/narration.txt (one scene per line; spell out codes the way they should be spoken).
3. Make the voice (from the project root):
   powershell -ExecutionPolicy Bypass -File tools\tts\chatterbox\make_voice.ps1 <topic>
   (one-time setup: tools\tts\chatterbox\install_chatterbox.ps1; quick fallback: tools\tts\make_voice_windows.ps1 run from the topic folder)
4. Write narration/scenes.json (one scene per narration line, "seg": n links it to voices/segNN.wav;
   see videos/λ-0331/narration/scenes.json and the scene types in styles/video/corrupted-terminal.md).
5. Render (uses the Chatterbox venv's Python, which has numpy/pillow/scipy):
   tools\tts\chatterbox\.venv\Scripts\python.exe tools\render\terminal_render.py <topic> info          # timings
   tools\tts\chatterbox\.venv\Scripts\python.exe tools\render\terminal_render.py <topic> stills s3@end # check frames
   tools\tts\chatterbox\.venv\Scripts\python.exe tools\render\terminal_render.py <topic> all           # → result/
   Scenes are timed to each voice file; typing speed is fitted to the voice.
