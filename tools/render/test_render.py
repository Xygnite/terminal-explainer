"""Plain-assert tests: python tools/render/test_render.py (venv python, PYTHONIOENCODING=utf-8)."""
import json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
PY = ROOT / 'tools' / 'tts' / 'chatterbox' / '.venv' / 'Scripts' / 'python.exe'
BASELINE = HERE / 'test_baseline_info.txt'

def make_topic(tmp, scenes, clips):
    """Fixture topic in tmp: scenes.json, testsrc2 clips {name: (w, h, secs)}, one real voice file."""
    tmp = Path(tmp)
    (tmp / 'narration').mkdir(parents=True, exist_ok=True)
    (tmp / 'clips').mkdir(exist_ok=True)
    (tmp / 'voices').mkdir(exist_ok=True)
    (tmp / 'narration' / 'scenes.json').write_text(json.dumps(scenes), encoding='utf-8')
    for name, (w, h, secs) in clips.items():
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=%dx%d:rate=30:duration=%s' % (w, h, secs),
                        '-pix_fmt', 'yuv420p', str(tmp / 'clips' / name)], check=True)
    shutil.copy(ROOT / 'videos' / 'scp-094' / 'voices' / 'seg01.wav', tmp / 'voices' / 'seg01.wav')
    return tmp

def info_lines(topic_name):
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    r = subprocess.run([str(PY), '-W', 'ignore', str(HERE / 'terminal_render.py'), topic_name, 'info'],
                       capture_output=True, text=True, encoding='utf-8', env=env, check=True)
    return r.stdout.splitlines()

def read_baseline():
    out, cur = {}, None
    for ln in BASELINE.read_text(encoding='utf-8').splitlines():
        if ln.startswith('== '):
            cur = out.setdefault(ln[3:], [])
        else:
            cur.append(ln)
    return out

def test_existing_topics_unchanged():
    for topic, lines in read_baseline().items():
        assert info_lines(topic) == lines, 'info output changed for ' + topic

if __name__ == '__main__':
    if '--baseline' in sys.argv:  # regenerate; only when the output is meant to change
        names = [d.name for d in sorted((ROOT / 'videos').iterdir()) if d.is_dir() and not d.name.startswith('_')]
        BASELINE.write_text(''.join('== %s\n%s\n' % (n, '\n'.join(info_lines(n))) for n in names), encoding='utf-8')
        sys.exit()
    tests = [f for k, f in sorted(globals().items()) if k.startswith('test_') and callable(f)]
    for f in tests:
        f()
    print('%d passed' % len(tests))
