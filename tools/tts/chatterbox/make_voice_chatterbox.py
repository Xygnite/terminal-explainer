"""Chatterbox voice generator for video-ai.

Reads  videos/<topic>/narration/narration.txt   (one line = one scene)
Writes videos/<topic>/voices/seg01.wav, seg02.wav, ...
Voice settings come from styles/voices/<style>.json
"""
import argparse, json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ.setdefault("HF_HOME", str(ROOT / "tools" / "tts" / "models" / "huggingface"))


def find_topic(name):
    p = Path(name)
    if p.is_dir():
        return p
    vids = ROOT / "videos"
    exact = vids / name
    if exact.is_dir():
        return exact
    hits = [d for d in vids.iterdir() if d.is_dir() and not d.name.startswith("_")
            and name.lower() in d.name.lower()]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"Topic '{name}' matched {[h.name for h in hits] or 'nothing'} in {vids}")


GEN_KEYS = ("exaggeration", "cfg_weight", "temperature", "repetition_penalty", "min_p", "top_p")


def load_style(name):
    return json.loads((ROOT / "styles" / "voices" / f"{name}.json").read_text(encoding="utf-8"))


def load_model(style, device=None):
    import torch
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    if style.get("model", "original") == "turbo":
        from chatterbox.tts_turbo import ChatterboxTurboTTS as Model
    else:
        from chatterbox.tts import ChatterboxTTS as Model
    return Model.from_pretrained(device=device), device


def split_line(line):
    """Sentences, with short ones glued onto the next: Chatterbox babbles on 1-3 word inputs ("A:", "Day six.")."""
    parts = []
    for s in (s for s in re.split(r"(?<=[.!?])\s+", line) if s.strip()):
        if parts and len(parts[-1].split()) < 6:
            parts[-1] += " " + s
        else:
            parts.append(s)
    if len(parts) > 1 and len(parts[-1].split()) < 6:
        last = parts.pop()  # pop first: "parts[-2] += parts.pop()" resolves -2 before the pop and overwrites the wrong sentence
        parts[-1] += " " + last
    # every word spoken once, in order (a past bug dropped one sentence and doubled another)
    assert " ".join(parts).split() == line.split(), parts
    return parts


def speak(model, line, style, i):
    """One narration line -> waveform tensor (1, n) at model.sr. i = segment number (for the seed)."""
    import torch
    ref = style.get("reference")
    ref_path = (ROOT / "styles" / "voices" / ref) if ref else None
    if ref_path and not ref_path.exists():
        print(f"Reference clip {ref_path} not found; using Chatterbox's default voice.")
        ref_path = None
    gen = {k: style[k] for k in GEN_KEYS if k in style}
    if ref_path:
        gen["audio_prompt_path"] = str(ref_path)
    if style.get("seed") is not None:
        torch.manual_seed(int(style["seed"]) + i)
    pause = torch.zeros(1, int(model.sr * float(style.get("sentence_pause", 0.35))))
    # one sentence at a time: keeps long lines from being cut off and gives deliberate pacing
    chunks = []
    for s in split_line(line):
        try:
            wav = model.generate(s, **gen)
        except TypeError:  # model variant without some of these settings
            wav = model.generate(s, audio_prompt_path=gen.get("audio_prompt_path")) if ref_path else model.generate(s)
        chunks += [wav.cpu(), pause]
    return torch.cat(chunks[:-1], dim=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("topic", help="topic folder (or part of its name) under videos/")
    ap.add_argument("--style", default="terminal-archivist", help="styles/voices/<style>.json")
    ap.add_argument("--only", help="redo only these segments, e.g. 3,7")
    ap.add_argument("--device", help="cuda or cpu (default: auto)")
    a = ap.parse_args()

    topic = find_topic(a.topic)
    style = load_style(a.style)
    lines = [l.strip() for l in (topic / "narration" / "narration.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    only = {int(x) for x in a.only.split(",")} if a.only else None

    import torchaudio as ta
    model, device = load_model(style, a.device)
    print(f"topic: {topic.name} | style: {a.style} | device: {device} | {len(lines)} segments")
    if device == "cpu":
        print("No GPU in use: expect roughly a minute or more per segment.")

    out = topic / "voices"
    out.mkdir(exist_ok=True)
    for i, line in enumerate(lines, 1):
        if only and i not in only:
            continue
        wav = speak(model, line, style, i)
        f = out / f"seg{i:02d}.wav"
        ta.save(str(f), wav, model.sr)
        secs = wav.shape[1] / model.sr
        print(f"saved {f.name}  ({secs:.1f}s)  {line[:60]}")
        # normal is ~2.2-2.9 words/s; a stalled chunk (long silence) or babble drags it far down, a cut-off line pushes it up
        wps = len(line.split()) / secs
        if not 1.6 <= wps <= 4.0:
            print(f"  CHECK {f.name}: {wps:.1f} words/s, likely a stall, babble or cut-off. Reword a sentence and redo with --only {i}")
    print("done")


if __name__ == "__main__":
    main()
