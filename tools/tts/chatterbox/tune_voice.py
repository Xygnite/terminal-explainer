"""A/B samples for tuning a voice style: delivery presets x post-FX variants on a few narration lines.

  tools\\tts\\chatterbox\\.venv\\Scripts\\python.exe tools\\tts\\chatterbox\\tune_voice.py 0331 --lines 4,9

Writes videos/<topic>/voices/tuning/*.wav and index.html (open it, listen, pick a row + column).
Copy the winning DELIVERY values into styles/voices/<style>.json and the POST values into its "post".
"""
import argparse, html, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "render"))
from make_voice_chatterbox import find_topic, load_style, load_model, speak
from terminal_audio import voice_fx, SR

# delivery = Chatterbox settings. Lower exaggeration = flatter; lower cfg_weight = slower; lower temperature = steadier
DELIVERY = {
    "A current":  dict(exaggeration=0.35, cfg_weight=0.35, temperature=0.7),
    "B flat":     dict(exaggeration=0.25, cfg_weight=0.30, temperature=0.6),
    "C slow":     dict(exaggeration=0.25, cfg_weight=0.20, temperature=0.6),
    "D steady":   dict(exaggeration=0.30, cfg_weight=0.50, temperature=0.5),
    "E monotone": dict(exaggeration=0.15, cfg_weight=0.30, temperature=0.5),
}
# post = render-time FX (terminal_audio.voice_fx; see its docstring for every knob)
S2 = dict(highpass=100, lowpass=7000, drive=1.5, room=0.15, noise_db=-36)  # measured from sample2.mp3
POST = {
    "console":       dict(),
    "sample2":       S2,
    "sample2 low":   dict(S2, pitch=-2),
    "glitch light":  dict(S2, stutter=0.08, dropout=0.10, burst=0.05),
    "glitch heavy":  dict(S2, stutter=0.25, dropout=0.30, burst=0.15, crush_bits=10),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("topic")
    ap.add_argument("--style", default="terminal-archivist")
    ap.add_argument("--lines", default="4,9", help="narration line numbers to test")
    ap.add_argument("--post-only", action="store_true", help="reuse the raw takes, redo only the post-FX columns")
    a = ap.parse_args()

    topic = find_topic(a.topic)
    base = load_style(a.style)
    lines = [l.strip() for l in (topic / "narration" / "narration.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    nums = [int(x) for x in a.lines.split(",")]
    out = topic / "voices" / "tuning"
    out.mkdir(parents=True, exist_ok=True)

    if not a.post_only:
        import torchaudio as ta
        model, device = load_model(base)
    rows = []
    for name, d in DELIVERY.items():
        style = {**base, **d}
        for n in nums:
            raw = out / f"{name.split()[0]}_seg{n:02d}_raw.wav"
            if not a.post_only:
                ta.save(str(raw), speak(model, lines[n - 1], style, n), model.sr)
            cells = []
            for pname, p in POST.items():
                f = out / f"{name.split()[0]}_seg{n:02d}_{pname.replace(' ', '-')}.wav"
                wavfile.write(f, SR, voice_fx(raw, **{"seed": n, **p}).astype(np.float32))
                cells.append(f.name)
            rows.append((name, d, n, cells))
            print(f"{name} / line {n} done", flush=True)

    th = "".join(f"<th>{k}<br><small>{v or 'default'}</small></th>" for k, v in POST.items())
    tr = "".join(
        f"<tr><td><b>{html.escape(name)}</b> &middot; line {n}<br><small>{d}</small></td>"
        + "".join(f'<td><audio controls preload="none" src="{c}"></audio></td>' for c in cells) + "</tr>"
        for name, d, n, cells in rows)
    texts = "".join(f"<p><b>Line {n}:</b> {html.escape(lines[n - 1])}</p>" for n in nums)
    (out / "index.html").write_text(
        "<!DOCTYPE html><meta charset='utf-8'><title>Voice tuning</title>"
        "<style>body{font:14px system-ui;background:#111;color:#cfe;padding:16px}td,th{padding:6px;border-bottom:1px solid #333;text-align:left}"
        "audio{width:220px}small{color:#8a9}</style>"
        f"<h2>Voice tuning: {html.escape(topic.name)}</h2>{texts}<table><tr><th>delivery</th>{th}</tr>{tr}</table>",
        encoding="utf-8")
    print("open", out / "index.html")


if __name__ == "__main__":
    main()
