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
    with tempfile.TemporaryDirectory() as tmp:  # hook without a clip key
        t = hook_fixture(tmp)
        sc = json.loads((t / 'narration' / 'scenes.json').read_text(encoding='utf-8'))
        del sc['scenes'][0]['hook']['clip']
        (t / 'narration' / 'scenes.json').write_text(json.dumps(sc), encoding='utf-8')
        try:
            R.load_scenes(t)
        except SystemExit as e:
            assert str(e) == 's1: hook needs "clip"', str(e)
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

def hook_fixture(tmp, seg=False, size=(640, 360), extra=()):
    hook = {'type': 'HOOK', 'hook': {'clip': 'clips/h.mp4', 'cam': 'CAM 03 // TEST 094', 'sub': 'SCP-094 :: ROOM 094',
                                     'status': 'TETHER: 2.1 M LEFT', 'reconstruction': True, 'window': 'CAM 03 // ROOM 094'}}
    if seg:
        hook['seg'] = 1
    return make_topic(tmp, {'header': ['T', 'T'], 'theme': 'amber', 'voice_style': 'terminal-archivist',
                            'scenes': [hook, *extra]}, {'h.mp4': (size[0], size[1], 6)})

def hook_scenes(t):
    cfg, S = R.load_scenes(t)
    R.assign_offsets(S)
    return S

def test_hook_unvoiced_duration():
    with tempfile.TemporaryDirectory() as tmp:
        s = hook_scenes(hook_fixture(tmp))[0]
        assert abs(s['dur'] - (4.0 + 1.2 + 1.2)) < 1e-6
        assert (s['hook']['full_end'], s['hook']['pull1'], s['hook']['pull2']) == (4.0, 1.2, 1.2)
        x0, y0, x1, y1 = R.HOOK_WIN  # grey feed is pre-fitted to the terminal window
        assert s['hook']['clip'].shape[1:] == (y1 - y0, x1 - x0) and s['hook']['colour'].shape[1:] == (720, 1280, 3)
        assert s['hook']['recon'] is True and s['window'] == 'CAM 03 // ROOM 094'

def test_hook_voiced_duration():
    from terminal_audio import SR
    with tempfile.TemporaryDirectory() as tmp:
        s = hook_scenes(hook_fixture(tmp, seg=True))[0]
        vlen = len(s['voice_audio']) / SR
        assert abs(s['hook']['full_end'] - max(4.0, R.VOICE_AT + vlen + 0.6)) < 1e-6
        assert abs(s['dur'] - (s['hook']['full_end'] + 2.4)) < 1e-6

def test_hook_frame_shapes():
    with tempfile.TemporaryDirectory() as tmp:
        s = hook_scenes(hook_fixture(tmp, size=(360, 640)))[0]  # portrait clip
        fe = s['hook']['full_end']
        for t in (0.5, fe + 0.6, fe + 1.8, s['dur'] - 0.05):
            assert R.frame_at(s, t, int(t * 30)).shape == (720, 1280, 3)
        assert R.hook_terminal(s, fe).size == (1280, 720)

def test_hook_pullback_changes():
    with tempfile.TemporaryDirectory() as tmp:
        s = hook_scenes(hook_fixture(tmp))[0]
        a, b = (R.frame_at(s, t, int(t * 30)).astype(int) for t in (0.5, s['dur'] - 0.05))
        assert np.abs(a - b).mean() > 10

def test_hook_alone():
    with tempfile.TemporaryDirectory() as tmp:
        S = hook_scenes(hook_fixture(tmp, extra=[{'type': 'x', 'page': 'P :: 1', 'events': [{'text': 'hello'}]}]))
        assert 'hook' not in S[1] and S[1]['window'] == 'P'
        for s in S:
            assert R.frame_at(s, 1.0, 30).shape == (720, 1280, 3)

def test_hook_dark_clip_stretched():
    def lit(dark):
        with tempfile.TemporaryDirectory() as tmp:
            t = hook_fixture(tmp)
            if dark:
                subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=30:duration=6',
                                '-vf', 'eq=brightness=-0.35', '-pix_fmt', 'yuv420p', str(t / 'clips' / 'h.mp4')], check=True)
            s = hook_scenes(t)[0]
            x0, y0, x1, y1 = R.HOOK_WIN
            a = np.asarray(R.hook_terminal(s, 1.0))[y0 + 4:y1 - 4, x0 + 4:x1 - 4]
            return (a == R.COL['g']).all(-1).mean()
    n, d = lit(False), lit(True)
    assert n / 2 <= d <= n * 2, (n, d)

def test_hook_missing_clip_exits():
    with tempfile.TemporaryDirectory() as tmp:
        t = hook_fixture(tmp)
        sc = json.loads((t / 'narration' / 'scenes.json').read_text(encoding='utf-8'))
        sc['scenes'][0]['hook']['clip'] = 'clips/gone.mp4'
        (t / 'narration' / 'scenes.json').write_text(json.dumps(sc), encoding='utf-8')
        try:
            R.load_scenes(t)
        except SystemExit as e:
            assert 'gone.mp4' in str(e)
        else:
            assert False, 'no exit'

DISK_SC = {'type': 'DISK', 'disk': {'label': 'SCP-094', 'files': ['A.TXT', 'B.TXT'], 'open': 1}}

def feed_scenes(tmp, recon=False, y0=None):
    sc = {'type': 'FEED', 'page': 'P :: 1', 'seg': 1, 'events': [{'text': 'THE ROOM WAS EMPTY', 'size': 28}], **({'y0': y0} if y0 else {}),
          'feed': {'clip': 'clips/f.mp4', 'cam': 'CAM 07 // DOCK', 'status': 'TETHER: 2.1 M LEFT', 'reconstruction': recon}}
    t = make_topic(tmp, {'header': ['T', 'T'], 'theme': 'amber', 'voice_style': 'terminal-archivist', 'scenes': [sc]}, {'f.mp4': (640, 360, 3)})
    return hook_scenes(t)[0]

def test_feed_fills_window():
    with tempfile.TemporaryDirectory() as tmp:
        s = feed_scenes(tmp)
        f = R.frame_at(s, 1.0, 0); x0, y0, x1, y1 = R.FEED_BOX
        assert f[y0 + 20:y0 + 200, x0 + 20:x1 - 20].std() > 15
        assert s['window'] == 'CAM 07 // DOCK' and s['feed']['masks'].shape[1:] == (y1 - y0, x1 - x0)

def test_feed_text_on_band():
    with tempfile.TemporaryDirectory() as tmp:
        s = feed_scenes(tmp)
        f = R.frame_at(s, 2.5, 0)
        row = f[470 + R.CONTENT_DY:470 + R.CONTENT_DY + 30, 100:1180].astype(int)
        assert (row.max(axis=2) > 150).sum() > 200  # typed text lit on the dark band

def test_feed_band_follows_y0():
    with tempfile.TemporaryDirectory() as tmp:
        s = feed_scenes(tmp, y0=400)
        a = R.draw_text_layer(s, 1.0, 30).convert('L')
        top = 400 + R.CONTENT_DY - 15
        mean = lambda y: np.asarray(a)[y:y + 10, 100:1180].mean()
        assert mean(top - 12) > 1.5 * mean(top + 2), (mean(top - 12), mean(top + 2))  # band darker than footage just above
        txt = np.asarray(a)[450:478, 100:1180].mean()  # the typed text row (y0 400 + CONTENT_DY)
        assert top < 450 and txt < 0.6 * mean(top - 12), (txt, mean(top - 12))  # text row lies inside the dark band

def test_feed_recon_tag():
    with tempfile.TemporaryDirectory() as tmp:
        x0, y0, x1, y1 = R.FEED_BOX
        red = lambda recon: (lambda a: int(((a[..., 0] > 200) & (a[..., 1] < 110)).sum()))(
            np.asarray(R.draw_text_layer(feed_scenes(tmp, recon), 2.0, 60).convert('RGB'))[y0:y0 + 120, x1 - 420:x1].astype(int))
        assert red(True) > red(False) > 0  # status box always, RECONSTRUCTION outline when set

def test_disk_after_hook_not_black():
    with tempfile.TemporaryDirectory() as tmp:
        h, d = hook_scenes(hook_fixture(tmp, extra=[DISK_SC]))
        assert d['disk']['after'] is h
        assert R.frame_at(d, 0.1, 3).mean() > 20
        tl = (round(h['dur'] * 30) - 1) / 30  # the hook's last rendered frame cuts to the disk's first
        last = R.frame_at(h, tl, round((h['offset'] + tl) * 30)).astype(int)
        first = R.frame_at(d, 0, round(d['offset'] * 30)).astype(int)
        assert np.abs(last - first).mean() < 12, np.abs(last - first).mean()

def test_disk_on_seam_after_hook():
    # the zoom's last frame cuts to the desktop without a jump; full-screen dither + grain differ ~21 per frame
    # anyway, so compare 8x block averages and frame means (crt_post flicker is random per process)
    with tempfile.TemporaryDirectory() as tmp:
        h, d = hook_scenes(hook_fixture(tmp, extra=[DISK_SC]))
        on = R.DISK['on']
        f1, f2, f3 = (R.frame_at(d, tt, round((d['offset'] + tt) * 30)) for tt in (on - 1 / 30, on, on + 0.3))
        blk = lambda a: np.asarray(R.Image.fromarray(a).reduce(8)).astype(int)
        assert np.abs(blk(f1) - blk(f2)).mean() < 15, np.abs(blk(f1) - blk(f2)).mean()
        assert abs(f2.mean() - f1.mean()) < 3, (f2.mean(), f1.mean())
        assert f2.mean() - f3.mean() > 8, (f2.mean(), f3.mean())

def test_disk_without_hook_unchanged():
    with tempfile.TemporaryDirectory() as tmp:
        t = make_topic(tmp, {'header': ['T', 'T'], 'theme': 'amber', 'voice_style': 'terminal-archivist', 'scenes': [DISK_SC]}, {})
        s = hook_scenes(t)[0]
        assert 'after' not in s['disk']
        md5 = lambda a: hashlib.md5(a.tobytes()).hexdigest()
        # pre-change hashes; crt_post seeds with hash(name), random per process, so desktop frames are hashed before post
        assert [md5(R.frame_at(s, tt, int(tt * 30))) for tt in (0.1, 2.0, 3.8)] == [
            '73e58adf2dea1a62266adb7e2cc2411c', '76e3c274b48c18039bccb193164dad50', 'aed2b873eb9ef1770d0a7ddff46362f4']
        assert [md5(R.draw_desktop(s, tt)) for tt in (R.DISK['load0'] + 0.5, 9.5)] == [
            '49022dee525f03f3b5ef4dd28f78a6de', '35a12f898e7a8a15dab5be88de78a07f']

def audio_fixture(tmp, scenes):
    import terminal_audio as A
    A.rng = np.random.default_rng(5)  # module rng: fixed seed so output is repeatable across processes
    S = hook_scenes(scenes)
    out = Path(tmp) / 'a.wav'
    A.make_audio(S, S[-1]['offset'] + S[-1]['dur'], out)
    return S, out

def test_audio_without_hook_unchanged():
    with tempfile.TemporaryDirectory() as tmp:
        t = make_topic(tmp, {'header': ['T', 'T'], 'theme': 'amber', 'voice_style': 'terminal-archivist',
                             'scenes': [DISK_SC, {'type': 'x', 'page': 'P :: 1', 'events': [{'text': 'hello'}]}]}, {})
        S, out = audio_fixture(tmp, t)
        assert hashlib.md5(out.read_bytes()).hexdigest() == 'da5b96b7d48fe0afd2adecde0176d4d2', hashlib.md5(out.read_bytes()).hexdigest()

def test_hook_audio():
    import wave
    with tempfile.TemporaryDirectory() as tmp:
        S, out = audio_fixture(tmp, hook_fixture(tmp, seg=True, extra=[DISK_SC]))
        with wave.open(str(out)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), np.int16)[::2].astype(float)
        h = S[0]['hook']; sr = 48000
        rms = lambda t0: np.sqrt((x[int(t0 * sr):int((t0 + 0.2) * sr)] ** 2).mean())
        for t in (h['full_end'], h['full_end'] + h['pull1']):
            assert rms(t) > 2 * rms(t - 0.2), (t, rms(t), rms(t - 0.2))

if __name__ == '__main__':
    if '--baseline' in sys.argv:  # regenerate; only when the output is meant to change
        names = [d.name for d in sorted((ROOT / 'videos').iterdir()) if d.is_dir() and not d.name.startswith('_')]
        BASELINE.write_text(''.join('== %s\n%s\n' % (n, '\n'.join(info_lines(n))) for n in names), encoding='utf-8')
        sys.exit()
    tests = [f for k, f in sorted(globals().items()) if k.startswith('test_') and callable(f)]
    for f in tests:
        f()
    print('%d passed' % len(tests))
