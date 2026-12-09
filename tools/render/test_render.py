"""Plain-assert tests: python tools/render/test_render.py (venv python, PYTHONIOENCODING=utf-8)."""
import json, os, shutil, subprocess, sys, tempfile, hashlib
from pathlib import Path
import numpy as np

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

sys.path.insert(0, str(HERE))
import terminal_render as R

def video_fixture(tmp):
    return make_topic(tmp, {'header': ['T', 'T'], 'theme': 'amber', 'voice_style': 'terminal-archivist', 'scenes': [
        {'type': 'x', 'page': 'P :: 1', 'image': {'src': 'clips/c.mp4', 'label': 'CAM 1'},
         'events': [{'text': 'hello', 'size': 24}], 'hold': 5}]}, {'c.mp4': (320, 240, 1), 'p.mp4': (360, 640, 1)})

def test_clip_loops():
    with tempfile.TemporaryDirectory() as tmp:
        t = video_fixture(tmp)
        fr = R.panel_video(t / 'clips' / 'c.mp4')
        assert fr.shape[1:] == (R.PANEL_H, R.PANEL_W) and 28 <= len(fr) <= 32
        assert set(np.unique(fr)) <= {0, 1}
        cfg, S = R.load_scenes(t)
        R.assign_offsets(S)
        R.frame_at(S[0], 5.9, 177)

def test_odd_aspect():
    with tempfile.TemporaryDirectory() as tmp:
        t = video_fixture(tmp)
        assert R.load_clip(t / 'clips' / 'p.mp4', 300, 220, 'contain').shape[1:] == (220, 300)
        assert R.load_clip(t / 'clips' / 'p.mp4', 1280, 720, 'cover').shape[1:] == (720, 1280)

def test_missing_clip_exits():
    with tempfile.TemporaryDirectory() as tmp:
        t = video_fixture(tmp)
        sc = json.loads((t / 'narration' / 'scenes.json').read_text(encoding='utf-8'))
        sc['scenes'][0]['image']['src'] = 'clips/nope.mp4'
        (t / 'narration' / 'scenes.json').write_text(json.dumps(sc), encoding='utf-8')
        try:
            R.load_scenes(t)
        except SystemExit as e:
            assert 'nope.mp4' in str(e)
        else:
            assert False, 'no exit'

def test_still_panel_unchanged():
    m = R.panel_image(ROOT / 'videos' / 'scp-094' / 'images' / 'sphere.png')
    assert hashlib.md5(m.tobytes()).hexdigest() == '7242dd2bd73805e625dea50d8bad58dd'  # pre-change mask

def test_panel_readout():
    with tempfile.TemporaryDirectory() as tmp:
        t = video_fixture(tmp)
        cfg, S = R.load_scenes(t)
        R.assign_offsets(S)
        def red(tt):
            a = np.asarray(R.draw_text_layer(S[0], tt, int(tt * 30)).convert('RGB'))[150:470, 880:1230].astype(int)
            return int(((a[..., 0] > 200) & (a[..., 1] < 110)).sum())
        assert red(2.2) > 0 and red(3.2) < red(2.2)

if __name__ == '__main__':
    if '--baseline' in sys.argv:  # regenerate; only when the output is meant to change
        names = [d.name for d in sorted((ROOT / 'videos').iterdir()) if d.is_dir() and not d.name.startswith('_')]
        BASELINE.write_text(''.join('== %s\n%s\n' % (n, '\n'.join(info_lines(n))) for n in names), encoding='utf-8')
        sys.exit()
    tests = [f for k, f in sorted(globals().items()) if k.startswith('test_') and callable(f)]
    for f in tests:
        f()
    print('%d passed' % len(tests))
