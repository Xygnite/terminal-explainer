"""Programmatic checks for the terminal-explainer test runs. Prints one line per check; LLM-judged ones say JUDGE."""
import json, re, sys, inspect, glob
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools' / 'render'))
import terminal_render as tr

EV_KEYS = set(inspect.signature(tr.ev).parameters)
SCENE_KEYS = {'seg', 'type', 'page', 'events', 't0', 'y0', 'dy', 'hold', 'image', 'crash', 'fade_in',
              'credits', 'no_out', 'voice_glitch'}
it = Path(sys.argv[1])


def find(run, name):
    hits = [p for p in (run / 'outputs').rglob(name) if '_template' not in p.parts]
    return hits[0] if hits else None


def new_topic(run):
    r = {}
    nar, sc = find(run, 'narration.txt'), find(run, 'scenes.json')
    lines = [l for l in nar.read_text(encoding='utf-8').splitlines() if l.strip()] if nar else []
    r[1] = (5 <= len(lines) <= 15, f'{len(lines)} narration lines in {nar}')
    try:
        cfg = json.loads(sc.read_text(encoding='utf-8'))
        S = cfg['scenes']
    except Exception as e:
        return {**r, 2: (False, f'scenes.json unreadable: {e}')}
    segs = [s['seg'] for s in S if 'seg' in s]
    r[2] = (segs == list(range(1, len(lines) + 1)), f'segs {segs}')
    last = S[-1]
    txt = ' '.join(e['text'] for e in last['events'])
    r[3] = ('seg' not in last and 'CC BY-SA' in txt and ('©' in txt or '(c)' in txt.lower()), txt[:150])
    crash = [s for s in S if s.get('crash')]
    r[4] = (bool(crash) and any(e.get('clear') and 'SIGNAL LOST' in e['text'] for e in crash[-1]['events']),
            f'{len(crash)} crash scenes')
    bad = [k for s in S for k in s if k not in SCENE_KEYS] + \
          [k for s in S for e in s['events'] for k in e if k not in EV_KEYS]
    try:  # the real loader must accept it (voices missing is fine: text timing is used)
        topic = sc.parent.parent
        tr.load_scenes(topic)
        loads = 'loads in terminal_render'
    except Exception as e:
        bad.append(f'load_scenes error: {e!r}'); loads = ''
    r[5] = (not bad, f'unknown/bad: {sorted(set(map(str, bad)))} {loads}')
    body = '\n'.join(lines)
    raw = re.findall(r'SAPS-12|\b4417\b|\b4421\b|\b4430\b|\bH07\b|\b212\b|\b188\b', body)
    r[6] = ('—' not in body and not re.search(r'[\[\]()]', body) and not raw, f'raw codes/numbers: {raw}')
    r[7] = (None, 'JUDGE')
    media = [p.name for p in (run / 'outputs').rglob('*') if p.suffix.lower() in ('.wav', '.mp4')]
    r[8] = (not media, f'media files: {media}')
    return r


def tune(run):
    r = {}
    st, sc = find(run, 'terminal-archivist.json'), find(run, 'scenes.json')
    style = json.loads(st.read_text(encoding='utf-8')) if st else {}
    r[1] = (style.get('exaggeration', 1) < 0.25, f"exaggeration {style.get('exaggeration')}, temperature {style.get('temperature')}")
    S = json.loads(sc.read_text(encoding='utf-8'))['scenes'] if sc else []
    vg = {s.get('seg', 'credits'): s['voice_glitch'] for s in S if 'voice_glitch' in s}
    r[2] = (set(vg) == {13} and vg[13] >= 2, f'voice_glitch per seg: {vg}')
    post = style.get('post', {})
    r[3] = ((post.get('stutter'), post.get('dropout'), post.get('burst')) == (0.08, 0.10, 0.05) if st else True,
            f"post {post}" if st else 'style not copied (unchanged)')
    reply = (run / 'outputs' / 'final_reply.md')
    text = reply.read_text(encoding='utf-8') if reply.exists() else ''
    r[4] = (None, 'JUDGE (make_voice.ps1 all lines): ' + ('found make_voice' if 'make_voice' in text else 'no make_voice in reply'))
    r[5] = (None, 'JUDGE (render all): ' + ('found "all"' if re.search(r'terminal_render\.py\S*\s+\S+\s+all', text) else 'no render all in reply'))
    return r


for case, fn in [('new-topic-narration-scenes', new_topic), ('tune-voice-and-ending-glitch', tune)]:
    for cfg in ('with_skill', 'without_skill'):
        run = it / case / cfg
        print(f'== {case} / {cfg}')
        for k, (ok, ev) in sorted(fn(run).items()):
            print(f'  {k}: {"PASS" if ok else ("JUDGE" if ok is None else "FAIL")}  {ev}')
