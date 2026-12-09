"""Corrupted-terminal renderer.

  python tools/render/terminal_render.py <topic> info             scene timings
  python tools/render/terminal_render.py <topic> stills s3@end    frames -> build/stills/
  python tools/render/terminal_render.py <topic> render [s1 s3]   scene clips -> build/
  python tools/render/terminal_render.py <topic> all              clips + audio -> result/<output>

Scenes come from videos/<topic>/narration/scenes.json; a scene with "seg": n is timed to voices/segNN.wav.
"""
import numpy as np, sys, os, subprocess, math, json, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[2]
W, H, FPS = 1280, 720, 30
VOICE_AT = 0.4   # voice starts this long into its scene (after the static burst)
VOICE_TAIL = 1.0  # scene keeps running this long after the voice ends
# DejaVu (Linux) or Cascadia Mono (ships with Windows 11); both have λ, █▓▒░ and ▮▯
FONTS = [('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'),
         ('C:/Windows/Fonts/DejaVuSansMono.ttf', 'C:/Windows/Fonts/DejaVuSansMono-Bold.ttf'),
         ('C:/Windows/Fonts/CascadiaMono.ttf', 'C:/Windows/Fonts/CascadiaMono.ttf')]
FONT, FONTB = next(f for f in FONTS if os.path.exists(f[0]))
_fc = {}
def font(size, bold=False):
    k = (size, bold)
    if k not in _fc:
        f = ImageFont.truetype(FONTB if bold else FONT, size)
        if FONTB == FONT:  # variable font: pick the weight
            f.set_variation_by_name('Bold' if bold else 'Regular')
        _fc[k] = f
    return _fc[k]

# Colour roles (keys kept from the first theme): g body, dim labels, white emphasis/headers,
# amber warnings/quotes (a highlight colour), red errors/alerts.
THEMES = {
    # amber CRT OS: amber on mottled dark brown, window chrome with hatched borders, pixel text
    'amber': dict(col={'g': (255, 160, 40), 'dim': (150, 92, 32), 'white': (255, 212, 120),
                       'amber': (255, 236, 120), 'red': (240, 82, 72)},
                  bg=(46, 26, 12), tint=(1.0, 0.62, 0.26), chrome=True, pixel=2),
    # first look: green phosphor, plain status lines
    'green': dict(col={'g': (110, 255, 150), 'dim': (55, 150, 90), 'white': (215, 255, 225),
                       'amber': (255, 184, 70), 'red': (255, 72, 60)},
                  bg=(0, 9, 5), tint=(0.4, 1.0, 0.6), chrome=False, pixel=0),
}
THEME, COL = {}, {}
def set_theme(name):
    if name not in THEMES:
        sys.exit('unknown theme %r (have: %s)' % (name, ', '.join(THEMES)))
    THEME.clear(); THEME.update(THEMES[name], name=name)
    COL.clear(); COL.update(THEME['col'])
set_theme('amber')
GL = '█▓▒░#%&@$?/\\'

# ---------------------------------------------------------------- scenes
def ev(text, col='g', size=26, speed=50, bold=False, fx=None, center=False,
       beep=None, glitch=0.0, gap=0.2, x=70, dy=None, wait=0.0, clear=False, y=300):
    return dict(text=text, col=col, size=size, speed=speed, bold=bold, fx=fx,
                center=center, beep=beep, glitch=glitch, gap=gap, x=x, dy=dy,
                wait=wait, clear=clear, y=y)

def stack(t0, y0, items, dy=42):
    """Sequence items: each starts after the previous finishes typing."""
    t, y, out = t0, y0, []
    for it in items:
        t += it['wait']
        it = dict(it); it['t'] = t; it['y'] = y
        if callable(it['text']):
            dur = it['speed']
        else:
            dur = len(it['text']) / it['speed'] if it['speed'] else 0.0
        it['end'] = t + dur
        out.append(it)
        t = it['end'] + it['gap']
        y += it['dy'] if it['dy'] is not None else dy
    return out

def progress(tl, total=1.8):
    p = max(0.0, min(1.0, tl / total))
    p = p ** 0.8
    n = int(p * 28)
    return '> RECOVERING  [' + '#' * n + '.' * (28 - n) + ']  %3d%%' % int(p * 100)

def find_topic(name):
    vids = ROOT / 'videos'
    if (vids / name).is_dir():
        return vids / name
    hits = [d for d in vids.iterdir() if d.is_dir() and not d.name.startswith('_') and name.lower() in d.name.lower()]
    if len(hits) != 1:
        sys.exit("topic '%s' matched %s" % (name, [h.name for h in hits] or 'nothing'))
    return hits[0]

def scaled(it, f):
    """Stretch an event's timing by f (f < 1 = faster)."""
    it = dict(it)
    if callable(it['text']):
        it['speed'] *= f          # for callables, speed is a duration
    elif it['speed']:
        it['speed'] /= f
    it['gap'] *= f; it['wait'] *= f
    return it

def load_voice(topic, sc, s, post):
    """Voice line of a scene with "seg" -> its length in seconds (0 if not recorded yet); sets voice_audio/voice_at."""
    if 'seg' not in sc:
        return 0.0
    wav = topic / 'voices' / ('seg%02d.wav' % sc['seg'])
    if not wav.exists():
        print('no voice yet for %s (%s): using text timing' % (s['name'], wav.name))
        return 0.0
    # FX applied here, not at mix time: stutters lengthen the line and the scene must fit it
    from terminal_audio import voice_fx, SR
    audio = voice_fx(wav, **{**post, 'seed': sc['seg'],
                             'glitch': post.get('glitch', 1.0) * sc.get('voice_glitch', 1.0)})
    s.update(voice_audio=audio, voice_at=VOICE_AT)
    return len(audio) / SR

def load_scenes(topic):
    cfg = json.loads((topic / 'narration' / 'scenes.json').read_text(encoding='utf-8'))
    set_theme(cfg.get('theme', 'amber'))
    post = json.loads((ROOT / 'styles' / 'voices' / (cfg.get('voice_style', 'terminal-archivist') + '.json'))
                      .read_text(encoding='utf-8')).get('post', {})
    S = []
    for i, sc in enumerate(cfg['scenes'], 1):
        items = [ev(**{**e, 'text': progress if e['text'] == '__progress__' else e['text']})
                 for e in sc.get('events', []) if not e.get('clear')]
        clears = [ev(**e) for e in sc.get('events', []) if e.get('clear')]
        t0, y0, dy = sc.get('t0', 0.3), sc.get('y0', 470 if 'feed' in sc else 110), sc.get('dy', 42)
        e = stack(t0, y0, items, dy)
        s = dict(name='s%d' % i, type=sc.get('type', ''), page=sc.get('page', ''), hdr=cfg['header'],
                 window=sc.get('window', sc.get('page', '').split(' :: ')[0]),
                 fade_in=sc.get('fade_in', False), credits=sc.get('credits', False),
                 no_out=sc.get('no_out', False), fit=1.0)
        if 'disk' in sc:  # unvoiced intro: insert a floppy, mount it, open a file
            dk = sc['disk']
            s.update(disk=dict(label=dk.get('label', 'ARCHIVE'), files=dk.get('files', []),
                               open=dk.get('open', 0), tl=DISK), events=[], dur=DISK['end'], fade_in=True)
            if S and 'hook' in S[-1]:  # continue from the hook's console view: no tilt, the terminal already on
                s['disk']['after'] = S[-1]
            S.append(s)
            continue
        if 'hook' in sc:  # opener: full-screen camera footage, pulled back onto the terminal and the console
            hk = sc['hook']
            if 'clip' not in hk:
                sys.exit('%s: hook needs "clip"' % s['name'])
            src = topic / hk['clip']
            if not src.exists():
                sys.exit('%s: hook clip not found: %s' % (s['name'], src))
            full_end = max(HOOK['min_full'], VOICE_AT + load_voice(topic, sc, s, post) + HOOK['tail'])
            colour = load_clip(src, W, H, 'cover', gray=False)
            s.update(hook=dict(clip=hook_feed(colour), colour=colour,
                               cam=hk.get('cam', ''), sub=hk.get('sub', ''), status=hk.get('status', ''),
                               recon=bool(hk.get('reconstruction')), window=hk.get('window', hk.get('cam', '')),
                               full_end=full_end, pull1=HOOK['pull1'], pull2=HOOK['pull2']),
                     events=[], dur=full_end + HOOK['pull1'] + HOOK['pull2'], fade_in=True, no_out=True)
            s['window'] = s['hook']['window']  # chrome() title of the content window
            S.append(s)
            continue
        if 'feed' in sc:  # text scene over CCTV footage filling the window
            fd = sc['feed']
            if 'clip' not in fd:
                sys.exit('%s: feed needs "clip"' % s['name'])
            src = topic / fd['clip']
            if not src.exists():
                sys.exit('%s: feed clip not found: %s' % (s['name'], src))
            g = stretch(load_clip(src, FW, FH, 'cover'))
            s.update(feed=dict(masks=np.stack([dither(Image.fromarray(f), 3 + i)[:FH, :FW] for i, f in enumerate(g)]),
                               cam=fd.get('cam', ''), status=fd.get('status', ''), recon=bool(fd.get('reconstruction'))))
            if 'window' not in sc:
                s['window'] = s['feed']['cam']
        vlen = load_voice(topic, sc, s, post)
        if vlen:
            # fit typing to the voice: finish by 85% of the line, slow down at most 1.6x
            f = min(1.6, (VOICE_AT + 0.85 * vlen - t0) / (e[-1]['end'] - t0))
            e = stack(t0, y0, [scaled(it, f) for it in items], dy)
            s['fit'] = f
        text_end = e[-1]['end']
        dur = max(VOICE_AT + vlen + VOICE_TAIL, text_end + 0.8) if vlen else text_end + sc.get('hold', 1.8)
        if sc.get('crash'):
            c0 = max(text_end + 1.1, VOICE_AT + vlen + 0.3) if vlen else text_end + 1.1
            s['crash'] = (c0, 0.7)
            for c in clears:
                c.update(t=c0 + 0.7, end=c0 + 0.7)
            e += clears
            dur = c0 + 0.7 + sc.get('hold', 2.4)
        img = sc.get('image')
        if img:
            img = img if isinstance(img, dict) else {}
            if 'src' in img:
                src = topic / img['src']
                vid = src.suffix.lower() in VIDEO_EXT
                if not src.exists():
                    sys.exit('%s: %s not found: %s' % (s['name'], 'clip' if vid else 'image', src))
                pic = dict(frames=panel_video(src)) if vid else dict(spec=panel_image(src))
            else:
                pic = dict(spec=make_specimen())  # built-in generic larva silhouette
            e.append(dict(ev('__image__', size=18, speed=0, x=905), t=1.0, end=4.0, y=170,
                          label=img.get('label', 'SPECIMEN CAPTURE'), **pic))
        s['events'] = e
        s['dur'] = dur
        S.append(s)
    return cfg, S

# ---------------------------------------------------------------- precompute
rng0 = np.random.default_rng(7)
NOISE = [rng0.normal(0, 1, (H, W, 1)).astype(np.float32) for _ in range(10)]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
nx, ny = (xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2)
r2 = nx * nx + ny * ny
VIG = np.clip(1.0 - 0.42 * r2 ** 1.2, 0, 1)[..., None].astype(np.float32)
SCAN = np.where((np.arange(H) % 3) == 2, 0.62, 1.0).astype(np.float32)[:, None, None]
k = 0.07
sx = nx * (1 + k * r2); sy = ny * (1 + k * r2)
MAPX = np.clip(((sx + 1) * W / 2), 0, W - 1).astype(np.int32)
MAPY = np.clip(((sy + 1) * H / 2), 0, H - 1).astype(np.int32)
OUTSIDE = ((np.abs(sx) > 1) | (np.abs(sy) > 1))

def _blotches(cells, seed):
    g = np.random.default_rng(seed).random((cells[1], cells[0])) * 255
    return np.asarray(Image.fromarray(g.astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255
# grimy screen: large smudges + finer mottling, 0.45..1.45 around the theme background colour
BGTEX = (0.45 + 0.7 * _blotches((16, 9), 21) + 0.3 * _blotches((64, 36), 22))[..., None]

_hatch = {}
def hatch():
    """Full-frame diagonal stripes in the theme's body colour (pasted through masks)."""
    if THEME['name'] not in _hatch:
        on = ((xx.astype(int) - yy.astype(int)) % 7) < 2
        a = np.zeros((H, W, 3), np.uint8); a[on] = COL['g']
        _hatch[THEME['name']] = Image.fromarray(a)
    return _hatch[THEME['name']]

def draw_window(img, box, title, ts=24):
    """Window chrome: double border with a hatched band, title bar with an X and a right-aligned title.
    Returns the y where content can start."""
    x0, y0, x1, y1 = box
    tb = ts + 20 if title is not None else 0  # title bar height; None = dialog without one
    m = Image.new('L', (W, H), 0); md = ImageDraw.Draw(m)
    md.rectangle(box, fill=255); md.rectangle([x0 + 7, y0 + 7, x1 - 7, y1 - 7], fill=0)
    if tb:
        md.rectangle([x0 + 7, y0 + 7 + tb, x1 - 7, y0 + 14 + tb], fill=255)
    img.paste(hatch(), (0, 0), m)
    d = ImageDraw.Draw(img); d.fontmode = '1'
    for r in ([x0, y0, x1, y1], [x0 + 7, y0 + 7, x1 - 7, y1 - 7]):
        d.rectangle(r, outline=COL['g'], width=2)
    if not tb:
        return y0 + 16
    for yl in (y0 + 7 + tb, y0 + 14 + tb):
        d.line([(x0 + 7, yl), (x1 - 7, yl)], fill=COL['g'], width=2)
    cx, cy, r = x0 + 7 + tb / 2, y0 + 7 + tb / 2, ts * 0.38
    for a, b in (((cx - r, cy - r), (cx + r, cy + r)), ((cx - r, cy + r), (cx + r, cy - r))):
        d.line([a, b], fill=COL['g'], width=3)
    f = font(ts, True)
    d.text((x1 - 22 - f.getlength(title), y0 + 7 + (tb - ts) / 2 - 3), title, font=f, fill=COL['white'])
    return y0 + 16 + tb

CONTENT_DY = 50  # amber chrome: the window title bar pushes content down
_chrome = {}
def chrome(scene):
    """Static per-scene frame: top bar box and the content window (cached)."""
    k = (THEME['name'], scene['name'])
    if k not in _chrome:
        img = Image.new('RGB', (W, H), (0, 0, 0))
        draw_topbar(img, scene['hdr'])
        draw_window(img, (30, 86, W - 30, H - 58), scene['window'] or scene['hdr'][0])
        _chrome[k] = img
    return _chrome[k]

def draw_topbar(img, hdr):
    d = ImageDraw.Draw(img); d.fontmode = '1'
    d.rectangle([30, 20, W - 30, 72], outline=COL['g'], width=3)
    f = font(22, True)
    d.text((50, 32), hdr[0], font=f, fill=COL['g'])
    d.text((W - 50 - f.getlength(hdr[1]), 32), hdr[1], font=f, fill=COL['g'])

PANEL_W, PANEL_H = 300, 220
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 * 255

def dither(im, seed=3):
    """Grey PIL image -> 0/1 ordered-dither mask of its size (the panel's phosphor look).
    Pixel themes dither on their coarser grid so the pixelation step keeps every dot."""
    p = THEME['pixel'] or 1
    h, w = im.height // p, im.width // p
    a = np.asarray(im.resize((w, h), Image.BOX)).astype(np.float32)
    a += np.random.default_rng(seed).normal(0, 28, a.shape)
    th = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w]
    return (a > th).astype(np.uint8).repeat(p, 0).repeat(p, 1)

def panel_image(path):
    """Any picture -> panel mask: greyscale, auto-contrast, fitted (up or down) onto black."""
    im = ImageOps.autocontrast(Image.open(path).convert('L'), cutoff=1)
    im = ImageOps.contain(im, (PANEL_W, PANEL_H))
    bg = Image.new('L', (PANEL_W, PANEL_H), 8)
    bg.paste(im, ((PANEL_W - im.width) // 2, (PANEL_H - im.height) // 2))
    return dither(bg.filter(ImageFilter.GaussianBlur(1)))

VIDEO_EXT = ('.mp4', '.mov', '.webm', '.mkv')

def load_clip(path, w, h, fit, gray=True):
    """Video -> uint8 (n, h, w) greyscale at FPS, or (n, h, w, 3) rgb24 if not gray.
    contain = letterbox on black, cover = scale + centre-crop."""
    pf = 'gray' if gray else 'rgb24'
    fit_vf = ('scale={w}:{h}:force_original_aspect_ratio=decrease,format={pf},pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x080808'
              if fit == 'contain' else 'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},format={pf}').format(w=w, h=h, pf=pf)
    # shortcut: clips longer than 30 s are cut (whole clip is held in memory); stream frames if long clips are ever needed
    r = subprocess.run(['ffmpeg', '-v', 'error', '-t', '30', '-i', str(path), '-vf', 'fps=%d,%s' % (FPS, fit_vf),
                        '-f', 'rawvideo', '-pix_fmt', pf, '-'], capture_output=True)
    if r.returncode or not r.stdout:
        sys.exit('cannot decode clip %s: %s' % (path, r.stderr.decode(errors='replace')))
    return np.frombuffer(r.stdout, np.uint8).reshape((-1, h, w) if gray else (-1, h, w, 3))

def panel_video(path):
    """Clip -> stack of panel masks (n, PANEL_H, PANEL_W): one autocontrast for the clip, dither noise varies per frame."""
    fr = load_clip(path, PANEL_W, PANEL_H, 'contain')
    lo, hi = np.percentile(fr, (1, 99))
    fr = np.clip((fr.astype(np.float32) - lo) * 255 / max(hi - lo, 1), 0, 255).astype(np.uint8)
    return np.stack([dither(Image.fromarray(f).filter(ImageFilter.GaussianBlur(1)), 3 + i) for i, f in enumerate(fr)])

def make_specimen():
    w, h = PANEL_W, PANEL_H
    im = Image.new('L', (w, h), 8)
    d = ImageDraw.Draw(im)
    # generic segmented larva silhouette, bent
    for i in range(9):
        a = i / 8.0
        cx = 40 + a * 220
        cy = 120 - 45 * math.sin(a * math.pi * 0.9)
        rad = 26 + 14 * math.sin(a * math.pi)
        d.ellipse([cx - rad, cy - rad * 0.8, cx + rad, cy + rad * 0.8], fill=int(120 + 90 * (i % 2)))
    return dither(im.filter(ImageFilter.GaussianBlur(3)))

# ---------------------------------------------------------------- drawing
def draw_text_layer(scene, t, frame):
    rng = np.random.default_rng(int(t * 12) + 1000)
    cleared = any(e.get('clear') and t >= e['t'] for e in scene['events'])
    framed = THEME['chrome'] and not scene.get('credits') and not cleared
    img = chrome(scene).copy() if framed else Image.new('RGB', (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    if THEME['pixel']:
        d.fontmode = '1'
    dy0 = CONTENT_DY if framed else 0
    fd = scene.get('feed')
    if fd and not cleared:
        m = fd['masks'][int(t * FPS) % len(fd['masks'])]
        arr = np.zeros(m.shape + (3,), np.uint8)
        arr[m == 1] = COL['g']
        img.paste(Image.fromarray(arr), FEED_BOX[:2])
        ys = [e['y'] for e in scene['events'] if e['text'] != '__image__' and not e.get('clear')]
        band = (FEED_BOX[0], min(ys or [FEED_BOX[3] - 60]) + dy0 - 15, FEED_BOX[2], FEED_BOX[3])  # dark band under the text
        img.paste(Image.blend(img.crop(band), Image.new('RGB', (band[2] - band[0], band[3] - band[1])), 0.82), band[:2])
        draw_cam_readout(d, FEED_BOX, t, scene['offset'], rec_only=False, status=fd['status'], recon=fd['recon'], size=22)
    if framed:
        f = font(22, True)
        c = '[T+%05.1f]' % (t + scene['offset'])
        d.text(((W - f.getlength(c)) / 2, 32), c, font=f, fill=COL['white'])
    if not scene.get('credits') and not cleared:
        f = font(20 if THEME['pixel'] else 17)
        if not THEME['chrome']:
            d.text((40, 26), scene['hdr'][0], font=f, fill=COL['dim'])
            right = '%s   T+%05.1f' % (scene['hdr'][1], t + scene['offset'])
            d.text((W - 40 - f.getlength(right), 26), right, font=f, fill=COL['dim'])
            d.line([(40, 56), (W - 40, 56)], fill=COL['dim'], width=1)
            d.line([(40, H - 58), (W - 40, H - 58)], fill=COL['dim'], width=1)
        d.text((40, H - 46), scene['page'], font=f, fill=COL['dim'])
        sig = 30 + int(rng.integers(0, 25))
        bars = int(sig / 20)
        s2 = 'SIGNAL ' + '▮' * bars + '▯' * (5 - bars) + ' %d%%' % sig
        d.text((W - 40 - f.getlength(s2), H - 46), s2, font=f, fill=COL['dim'])

    last = None
    for e in scene['events']:
        if t < e['t']:
            continue
        if cleared and not e.get('clear'):
            continue
        if e['text'] == '__image__':
            draw_image(img, dict(e, y=e['y'] + dy0, offset=scene['offset']), t, rng)
            continue
        fnt = font(e['size'], e['bold'])
        if callable(e['text']):
            full = e['text'](t - e['t'])
            txt = full
            typing = t < e['end']
        else:
            full = e['text']
            if e['speed']:
                n = int((t - e['t']) * e['speed'])
            else:
                n = len(full)
            txt = full[:n]
            typing = n < len(full)
        if e['fx'] == 'corrupt':
            txt = ''.join(GL[rng.integers(len(GL))] if (c == '█' or (c in '&%.' and rng.random() < 0.3)) else c for c in txt)
        if e['fx'] == 'blink' and not typing and int((t - e['end']) * 3) % 2 == 1:
            last = None; continue
        if e['fx'] == 'blink_slow' and int((t - e['t']) * 1.4) % 2 == 1:
            continue
        x = (W - fnt.getlength(full)) / 2 if e['center'] else e['x']
        col = COL[e['col']]
        if e['fx'] == 'title':
            # jitter in the first moments
            age = t - e['t']
            if age < 0.6:
                x += int(rng.integers(-14, 14))
        y = e['y'] + (0 if e.get('clear') else dy0)
        d.text((x, y), txt, font=fnt, fill=col, **(dict(stroke_width=1, stroke_fill=(0, 0, 0)) if fd else {}))
        if typing and e['speed']:
            cx = x + fnt.getlength(txt)
            d.rectangle([cx + 2, y + 4, cx + e['size'] * 0.58, y + e['size'] + 2], fill=col)
        last = (e, fnt, full, txt, x, y)
    # idle cursor
    if last is not None and len(last) == 6:
        e, fnt, full, txt, x, y = last
        if t >= e['end'] and not e['center'] and e['speed'] and int(t * 2.2) % 2 == 0:
            cx = x + fnt.getlength(txt)
            d.rectangle([cx + 6, y + 4, cx + 4 + e['size'] * 0.58, y + e['size'] + 2], fill=COL[e['col']])
    if THEME['pixel']:  # chunky pixels: everything drawn crisp, then shown at 1/pixel resolution
        p = THEME['pixel']
        img = img.resize((W // p, H // p), Image.NEAREST).resize((W, H), Image.NEAREST)
    return img

def cam_clock(t, offset):
    """CCTV readout state: REC dot shown (blinks), timecode running from 14:02:17."""
    sec = 14 * 3600 + 2 * 60 + 17 + int(offset + t)
    return int(t) % 2 == 0, '%02d:%02d:%02d' % (sec // 3600 % 24, sec // 60 % 60, sec % 60)

def red_tag(d, right, y, h, s, pad, fill, **k):
    """Red-framed tag ending at x=right: status (fill True) or RECONSTRUCTION (red text; fill = plate colour or None)."""
    fs = font(20, True)
    w = fs.getlength(s)
    d.rectangle([right - pad - w, y, right, y + h], fill=(170, 22, 22) if fill is True else fill, outline=(230, 40, 40), width=2)
    d.text((right - pad / 2 - w, y + (h - 24) // 2), s, font=fs, fill=(255, 255, 255) if fill is True else (230, 40, 40), **k)

def draw_cam_readout(d, box, t, offset, rec_only=True, status='', recon=False, size=18):
    """CCTV readout inside box: blinking REC top-left, timecode bottom-right.
    rec_only=False adds the red status box top-right and, when recon, the RECONSTRUCTION tag under it."""
    f, red, dark = font(size, True), (230, 40, 40), (0, 0, 0)
    def txt(x, y, s, col):  # 1-px dark outline so it reads on bright footage
        d.rectangle([x - 4, y - 2, x + f.getlength(s) + 4, y + size + 4], fill=dark)  # plate: the outline alone drowns on bright footage
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            d.text((x + dx, y + dy), s, font=f, fill=dark)
        d.text((x, y), s, font=f, fill=col)
    x0, y0, x1, y1 = box
    rec, tc = cam_clock(t, offset)
    if rec:
        d.ellipse([x0 + 8, y0 + 10, x0 + 20, y0 + 22], fill=red, outline=dark)
        txt(x0 + 26, y0 + 5, 'REC', red)
    txt(x1 - 8 - f.getlength(tc), y1 - size - 8, tc, COL['white'])
    if not rec_only:
        y = y0 + 8
        if status:
            red_tag(d, x1 - 10, y, 36, status, 24, True); y += 44
        if recon:
            red_tag(d, x1 - 10, y, 32, 'RECONSTRUCTION', 12, dark, stroke_width=2, stroke_fill=dark)

def draw_image(img, e, t, rng):
    p = THEME['pixel'] or 1
    x0, y0 = e['x'] - e['x'] % p, e['y'] - e['y'] % p  # on the pixel grid, so no dots are dropped
    video = 'frames' in e
    spec = e['frames'][int((t - e['t']) * FPS) % len(e['frames'])] if video else e['spec']
    h, w = spec.shape
    if THEME['chrome']:
        draw_window(img, (x0 - 14, y0 - 54, x0 + w + 14, y0 + h + 12), e['label'], ts=18)
    d = ImageDraw.Draw(img)
    if THEME['pixel']:
        d.fontmode = '1'
    if not THEME['chrome']:
        d.rectangle([x0 - 8, y0 - 8, x0 + w + 8, y0 + h + 8], outline=COL['dim'], width=1)
    prog = max(0.0, min(1.0, (t - e['t']) / (1.0 if video else e['end'] - e['t'])))  # load progress
    rows = int(prog * h * (1 if video else 0.62)) // 6 * 6  # stills: only 62% ever loads; whole 6-row bands
    arr = np.zeros((h, w, 3), np.uint8)
    lit = spec[:rows].copy()
    if video and prog >= 1:  # loaded: full frame, ~2 random bands glitch sideways per frame
        rows = h
        lit = spec.copy()
        for r in rng.integers(0, h // 6, 2) * 6:
            if rng.random() < 0.1:
                lit[r:r + 6] = np.roll(lit[r:r + 6], int(rng.integers(-15, 15)) * p, axis=1)
    else:  # corrupted rows: shifted / dropped
        for r in range(0, rows, 6):
            if rng.random() < 0.25:
                lit[r:r + 6] = np.roll(lit[r:r + 6], int(rng.integers(-15, 15)) * p, axis=1)
    arr[:rows][lit == 1] = COL['g']
    # remaining area: static
    if rows < h:
        st = (rng.random(((h - rows) // p + 1, w // p)) < 0.12).repeat(p, 0).repeat(p, 1)[:h - rows, :w]
        arr[rows:][st] = COL['dim']
    img.paste(Image.fromarray(arr), (x0, y0))
    f = font(18 if THEME['pixel'] else 15)
    lbl = '[LIVE FEED — SIGNAL %d%%]' % (30 + int(rng.integers(0, 25))) if video else '[CORRUPTED — %d%% RECOVERED]' % int(prog * 62)
    d.text((x0 + w / 2 - f.getlength(lbl) / 2, y0 + h + 16), lbl, font=f, fill=COL['dim'])
    if not THEME['chrome']:
        d.text((x0, y0 - 30), e['label'], font=f, fill=COL['dim'])
    if video:
        draw_cam_readout(d, (x0, y0, x0 + w, y0 + h), t, e['offset'])

# ---------------------------------------------------------------- disk intro
# seconds into the intro: disk slides in, LED goes green, zoom into the screen, CRT power-on,
# "loading" + "mounted" dialogs, double-click the disk icon, then the file
DISK = dict(ins0=0.4, reach=1.9, ins1=3.0, led=3.2, zoom0=3.6, on=4.2, load0=4.7, load1=6.4, mount=6.5,
            ok=7.6, icon=7.8, dbl=8.7, win=9.1, open=10.2, end=11.3)
SCREEN = (352, 72, 928, 396)  # the monitor's screen in the hardware view (16:9, the zoom target)
SLOT_Y = 536
TILT = 300  # px the hardware camera starts below the console view

def smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)

def floppy(label):
    """A generic 3.5-inch disk seen from above, shutter end first."""
    w, h = 256, 264
    im = Image.new('RGB', (w, h), (38, 38, 44)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(20, 20, 24), width=3)
    d.rectangle([76, 0, 196, 92], fill=(150, 152, 156))     # metal shutter
    d.rectangle([150, 14, 178, 80], fill=(40, 40, 44))      # shutter window
    d.rectangle([20, 116, 236, 250], fill=(214, 204, 176))  # paper label
    for y in (178, 206, 232):
        d.line([(36, y), (220, y)], fill=(150, 140, 120), width=2)
    f = font(24, True)
    d.text((w / 2 - f.getlength(label) / 2, 132), label, font=f, fill=(40, 34, 30))
    d.polygon([(w - 1, h - 1), (w - 15, h - 1), (w - 1, h - 15)], fill=(16, 13, 10))  # write-protect notch corner
    return im

def draw_hand(d, ax, ay):
    """First-person right hand in a work glove; (ax, ay) is the thumb tip."""
    P = lambda pts: [(ax + x, ay + y) for x, y in pts]
    glove, shade, light = (92, 78, 52), (66, 55, 36), (120, 103, 72)
    d.polygon(P([(30, 180), (190, 140), (330, 900), (120, 900)]), fill=(46, 48, 54))      # sleeve
    d.polygon(P([(-30, 40), (70, 20), (170, 60), (195, 135), (30, 185), (-20, 120)]), fill=glove)  # back of hand
    d.line(P([(60, 70), (150, 90)]), fill=shade, width=4)                                  # knuckle seam
    d.polygon(P([(20, 160), (190, 120), (205, 160), (35, 205)]), fill=(34, 35, 40))       # cuff
    d.polygon(P([(-16, 6), (16, 2), (30, 60), (40, 110), (0, 120), (-22, 60)]), fill=glove)  # thumb
    d.ellipse([ax - 16, ay - 8, ax + 16, ay + 22], fill=glove)
    d.line(P([(-6, 14), (-12, 60), (2, 105)]), fill=light, width=4)                       # highlight
    d.line(P([(14, 40), (26, 100)]), fill=shade, width=3)

def draw_hardware(scene, t):
    """First-person view of a maintenance console (generic, our own drawing)."""
    HC = H + TILT  # taller canvas: the camera starts tilted down at the hand
    img = Image.new('RGB', (W, HC), (16, 13, 10))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 380, W, HC], fill=(58, 50, 42))                      # console panel
    d.line([(0, 380), (W, 380)], fill=(84, 74, 62), width=3)
    for x in (420, 860):
        d.line([(x, 380), (x, HC)], fill=(36, 31, 26), width=3)
    for x in (30, 390, 450, 830, 890, 1250):
        for y in (410, 690, 970):
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(40, 35, 30))      # rivets
    d.rectangle([300, 30, 980, 440], fill=(72, 64, 54), outline=(44, 38, 32), width=4)  # monitor
    sx0, sy0, sx1, sy1 = SCREEN
    d.rectangle(SCREEN, fill=(22, 18, 14))
    d.polygon([(sx0 + 40, sy0 + 10), (sx0 + 130, sy0 + 10), (sx0 + 60, sy1 - 10), (sx0 + 10, sy1 - 10)],
              fill=(30, 26, 21))                                            # glass reflection
    d.rectangle([430, 470, 850, 610], fill=(80, 71, 60), outline=(44, 38, 32), width=3)  # drive
    d.rectangle([480, SLOT_Y - 8, 800, SLOT_Y + 8], fill=(6, 5, 4))         # slot
    disk = 'disk' in scene  # no disk (HOOK pull-back): empty console, camera level, red LED
    d.rectangle([812, SLOT_Y - 4, 826, SLOT_Y + 4], fill=(60, 230, 90) if disk and t >= DISK['led'] else (230, 50, 40))
    if not disk:
        return img.crop((0, 0, W, H)).resize((W // 3, H // 3), Image.BOX).resize((W, H), Image.NEAREST)
    T = DISK
    fl = floppy(scene['disk']['label'])
    # carried up to the slot, a short pause, then pushed in
    lined, home = SLOT_Y + 4, SLOT_Y - fl.height + 10
    u = smooth((t - T['ins0']) / (T['reach'] - T['ins0']))
    top = 960 + (lined - 960) * u
    top += (home - lined) * smooth((t - T['reach'] - 0.3) / (T['ins1'] - T['reach'] - 0.3))
    top = int(top)
    x = int(512 + 300 * (1 - u))  # brought in from the lower right
    cut = max(0, SLOT_Y + 8 - top)  # the part already inside the drive is hidden
    if cut < fl.height:
        img.paste(fl.crop((0, cut, fl.width, fl.height)), (x, top + cut))
    # thumb on the label, held back by the slot at the end, then the hand pulls away
    ay = min(max(top + 120, SLOT_Y + 30), top + fl.height - 6)
    ay += 700 * smooth((t - T['ins1'] - 0.15) / 0.7)
    if ay < HC + 40:
        draw_hand(d, x + 200, ay)
    hk = scene['disk'].get('after')
    cy = 0 if hk else int(TILT * (1 - smooth((t - T['reach'] + 0.3) / 0.9)))  # tilt up to the console
    img = img.crop((0, cy, W, cy + H))
    p = 3  # chunkier than the OS text: a low-res "camera"
    img = img.resize((W // p, H // p), Image.BOX).resize((W, H), Image.NEAREST)
    z = smooth((t - DISK['zoom0']) / (DISK['on'] - DISK['zoom0']))
    if hk:  # the monitor keeps showing the hook's terminal, its footage still playing
        return on_monitor(img, monitor_feed(hk, hk['dur'] + t), lerp_box((0, 0, W, H), SCREEN, z))
    if z > 0:
        box = tuple(a + (b - a) * z for a, b in zip((0, 0, W, H), SCREEN))
        img = img.resize((W, H), Image.NEAREST, box=box)
    return img

def floppy_icon(d, x, y, s, sel):
    fg, bg = ((0, 0, 0), COL['g']) if sel else (COL['g'], (0, 0, 0))
    d.polygon([(x, y), (x + s - 10, y), (x + s, y + 10), (x + s, y + s), (x, y + s)], fill=bg, outline=fg, width=3)
    d.rectangle([x + 14, y, x + s - 18, y + 18], outline=fg, width=2)
    d.rectangle([x + s - 30, y + 4, x + s - 24, y + 14], fill=fg)
    d.rectangle([x + 8, y + 28, x + s - 8, y + s - 6], outline=fg, width=2)

def doc_icon(d, x, y, sel):
    fg, bg = ((0, 0, 0), COL['g']) if sel else (COL['g'], (0, 0, 0))
    d.polygon([(x, y), (x + 30, y), (x + 44, y + 14), (x + 44, y + 56), (x, y + 56)], fill=bg, outline=fg, width=3)
    d.line([(x + 30, y), (x + 30, y + 14), (x + 44, y + 14)], fill=fg, width=2)
    for yy_ in (24, 34, 44):
        d.line([(x + 8, y + yy_), (x + 36, y + yy_)], fill=fg, width=2)

def label_at(d, cx, y, text, sel, size=18):
    f = font(size, True)
    w = f.getlength(text)
    if sel:
        d.rectangle([cx - w / 2 - 4, y - 2, cx + w / 2 + 4, y + size + 4], fill=COL['g'])
    d.text((cx - w / 2, y), text, font=f, fill=(0, 0, 0) if sel else COL['g'])

ICON = (1100, 140, 56)  # disk icon x, y, size
WIN = (300, 150, 980, 540)

def file_xy(i):
    # 3 icons per row fit WIN; shortcut: 7+ files run into the "OPENING" line, add a third row then
    return 418 + i % 3 * 200, WIN[1] + 90 + i // 3 * 130

def cursor_at(t, dk):
    T = DISK
    fx, fy = file_xy(dk['open'])
    keys = [(T['mount'] + 0.1, 760, 600), (T['ok'] - 0.12, 640, 390), (T['icon'] + 0.1, 640, 390),
            (T['dbl'] - 0.1, ICON[0] + 28, ICON[1] + 30), (T['win'] + 0.3, ICON[0] + 28, ICON[1] + 30),
            (T['open'] - 0.1, fx + 22, fy + 30)]
    if t <= keys[0][0]:
        return keys[0][1:]
    for (t0, x0, y0), (t1, x1, y1) in zip(keys, keys[1:]):
        if t <= t1:
            u = smooth((t - t0) / (t1 - t0))
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    return keys[-1][1:]

def zoom_rects(d, a, b, u):
    """Classic window-open outline: three rectangles moving from box a to box b."""
    for q in (0.0, 0.15, 0.3):
        v = min(1.0, max(0.0, u - q) / (1 - 0.3))
        if 0 < v < 1:
            d.rectangle([a[i] + (b[i] - a[i]) * v for i in range(4)], outline=COL['g'], width=2)

def draw_desktop(scene, t):
    """The terminal OS after power-on: mount dialogs, disk icon, file window."""
    T, dk = DISK, scene['disk']
    img = Image.new('RGB', (W, H), (0, 0, 0))
    if 'after' in dk:  # dialogs open over the live feed, dimming to 35% just after the zoom lands
        img = Image.blend(img, hook_terminal(dk['after'], dk['after']['dur'] + t), 1 - 0.65 * smooth((t - T['on']) / 0.3))
    draw_topbar(img, scene['hdr'])
    d = ImageDraw.Draw(img); d.fontmode = '1'
    f = font(22, True)
    c = '[T+%05.1f]' % (t + scene['offset'])
    d.text(((W - f.getlength(c)) / 2, 32), c, font=f, fill=COL['white'])
    f = font(44, True)
    d.text(((W - f.getlength(scene['hdr'][1])) / 2, 330), scene['hdr'][1], font=f, fill=COL['dim'])
    st = 'READING' if T['load0'] <= t < T['load1'] else 'MOUNTED' if t >= T['mount'] else 'READY'
    d.text((40, H - 46), 'DRIVE A :: ' + st, font=font(20), fill=COL['dim'])
    f = font(24, True)
    if T['load0'] <= t < T['mount']:
        box = (390, 270, 890, 430)
        d.rectangle(box, fill=(0, 0, 0)); draw_window(img, box, None)
        msg = 'NEW DISK DETECTED. LOADING'
        x = (W - f.getlength(msg + '...')) / 2
        d.text((x, 300), msg + '.' * (int(t * 3) % 3 + 1), font=f, fill=COL['white'])
        d.rectangle([430, 350, 850, 385], outline=COL['g'], width=2)
        u = math.floor(14 * min(1.0, (t - T['load0']) / (T['load1'] - T['load0']))) / 14
        if u > 0:
            m = Image.new('L', (W, H), 0)
            ImageDraw.Draw(m).rectangle([434, 354, 434 + 412 * u, 381], fill=255)
            img.paste(hatch(), (0, 0), m)
    if T['mount'] <= t < T['ok'] + 0.2:
        box = (420, 270, 860, 440)
        d.rectangle(box, fill=(0, 0, 0)); draw_window(img, box, None)
        msg = 'DISK MOUNTED ON DESKTOP.'
        d.text(((W - f.getlength(msg)) / 2, 300), msg, font=f, fill=COL['white'])
        down = t >= T['ok']
        d.rectangle([590, 365, 690, 410], outline=COL['g'], fill=COL['g'] if down else (0, 0, 0), width=2)
        d.text((640 - f.getlength('OK') / 2, 374), 'OK', font=f, fill=(0, 0, 0) if down else COL['g'])
    if t >= T['icon']:
        x, y, s = ICON
        sel = t >= T['dbl']
        floppy_icon(d, x, y, s, sel)
        label_at(d, x + s / 2, y + s + 10, dk['label'], sel)
    if t >= T['win']:
        u = (t - T['win']) / 0.25
        if u < 1:
            zoom_rects(d, (ICON[0], ICON[1], ICON[0] + ICON[2], ICON[1] + ICON[2]), WIN, u)
        else:
            d.rectangle(WIN, fill=(0, 0, 0))
            draw_window(img, WIN, dk['label'])
            for i, name in enumerate(dk['files']):
                x, y = file_xy(i)
                sel = i == dk['open'] and t >= T['open']
                doc_icon(d, x, y, sel)
                label_at(d, x + 22, y + 66, name, sel)
            if t >= T['open'] + 0.2 and dk['files']:
                d.text((330, WIN[3] - 46), 'OPENING %s%s' % (dk['files'][dk['open']], '.' * (int(t * 4) % 4)),
                       font=font(20), fill=COL['dim'])
            u = (t - T['open'] - 0.45) / 0.5
            if 0 < u < 1:
                fx, fy = file_xy(dk['open'])
                zoom_rects(d, (fx, fy, fx + 44, fy + 56), (30, 86, W - 30, H - 58), u)
    if t >= T['mount']:
        cx, cy = cursor_at(t, dk)
        pts = [(0, 0), (0, 26), (7, 19), (12, 30), (16, 28), (11, 17), (20, 17)]
        d.polygon([(cx + a, cy + b) for a, b in pts], fill=COL['white'], outline=(0, 0, 0), width=2)
    p = THEME['pixel'] or 1
    if p > 1:
        img = img.resize((W // p, H // p), Image.NEAREST).resize((W, H), Image.NEAREST)
    return img

# ---------------------------------------------------------------- hook
# seconds: full-screen footage for min_full (or until the voice ends + tail), then two pull-backs
HOOK = dict(min_full=4.0, tail=0.6, pull1=1.2, pull2=1.2)
HOOK_WIN = (37, 143, W - 37, H - 65)  # the terminal's content window, inside chrome()'s borders
FEED_BOX = HOOK_WIN  # CAM FEED scenes fill the same window
FW, FH = FEED_BOX[2] - FEED_BOX[0], FEED_BOX[3] - FEED_BOX[1]
_cy, _hh = (HOOK_WIN[1] + HOOK_WIN[3]) / 2, (HOOK_WIN[2] - HOOK_WIN[0]) * 9 / 32
HOOK_COVER = (HOOK_WIN[0], _cy - _hh, HOOK_WIN[2], _cy + _hh)  # the 16:9 frame cover-fitted to the window

def lerp_box(a, b, u):
    return tuple(p + (q - p) * u for p, q in zip(a, b))

def view_of(a, z):
    """Box a in the coordinates of a W x H view of box z."""
    sx, sy = W / (z[2] - z[0]), H / (z[3] - z[1])
    return ((a[0] - z[0]) * sx, (a[1] - z[1]) * sy, (a[2] - z[0]) * sx, (a[3] - z[1]) * sy)

def hook_index(scene, t):
    # shortcut: clips loop when shorter than the scene (the following DISK keeps showing the feed); render hook clips at least the hook scene length + 5 s
    return int(round(t * FPS)) % len(scene['hook']['clip'])

def stretch(g):
    """Grey frame stack with its 1/99 percentiles stretched to 0..255 once per clip (dark Blender renders)."""
    lo, hi = np.percentile(g[:, ::4, ::4], (1, 99))
    return np.clip((np.arange(256) - lo) * 255 / max(hi - lo, 1), 0, 255).astype(np.uint8)[g]  # as a lookup table

def hook_feed(colour):
    """Colour stack -> grey frames cover-fitted to the terminal window, contrast-stretched once per clip (as panels)."""
    x0, y0, x1, y1 = HOOK_WIN
    return stretch(np.stack([np.asarray(ImageOps.fit(Image.fromarray(f).convert('L'), (x1 - x0, y1 - y0))) for f in colour]))

def draw_readout(d, hk, t, offset):
    """Full-screen CCTV readout: camera + sub-line, blinking REC, RECONSTRUCTION tag, redacted date + timecode, status."""
    red, wh, k = (230, 40, 40), (255, 255, 255), dict(stroke_width=2, stroke_fill=(0, 0, 0))
    rec, tc = cam_clock(t, offset)
    f, fs = font(26, True), font(20, True)
    d.text((40, 30), hk['cam'], font=f, fill=wh, **k)
    d.text((40, 66), hk['sub'], font=fs, fill=wh, **k)
    x = W - 40 - f.getlength('REC')
    if rec:
        d.ellipse([x - 30, 36, x - 10, 56], fill=red, outline=(0, 0, 0), width=2)
        d.text((x, 30), 'REC', font=f, fill=red, **k)
    if hk['recon']:
        red_tag(d, W - 40, 72, 32, 'RECONSTRUCTION', 12, None, **k)
    d.text((40, H - 64), '█/█/20█  ' + tc, font=f, fill=wh, **k)
    if hk['status']:
        red_tag(d, W - 40, H - 72, 36, hk['status'], 24, True)

def cam_look(scene, t):
    """The footage at t as a security camera: colour 30% desaturated, slightly soft, readout on top."""
    hk = scene['hook']
    c = hk['colour'][hook_index(scene, t)].astype(np.float32)
    c = c * 0.7 + (c @ np.float32([0.299, 0.587, 0.114]))[..., None] * 0.3
    img = Image.fromarray(c.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    draw_readout(ImageDraw.Draw(img), hk, t, scene['offset'])
    return img

def hook_terminal(scene, t):
    """The amber terminal with the live feed (amber dither) filling its content window: the end of pull-back 1."""
    x0, y0, x1, y1 = HOOK_WIN
    i = hook_index(scene, t)
    fr = Image.fromarray(scene['hook']['clip'][i])
    arr = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    m = dither(fr, 3 + i)
    arr[:m.shape[0], :m.shape[1]][m == 1] = COL['g']
    img = chrome(scene).copy()
    img.paste(Image.fromarray(arr), (x0, y0))
    p = THEME['pixel'] or 1
    return img.resize((W // p, H // p), Image.NEAREST).resize((W, H), Image.NEAREST) if p > 1 else img

def monitor_feed(scene, t):
    """hook_terminal as a screen filmed by the camera: it already has its CRT look
    (fading the CRT in over the whole frame ghosted: barrel-distorted and straight copies overlap)."""
    return Image.fromarray(crt_post(hook_terminal(scene, t), scene, t, int(round((scene['offset'] + t) * FPS))))

def on_monitor(hw, screen, z):
    """The pixelated console view hw seen through box z, with screen pasted sharp on the monitor."""
    hw = hw.resize((W, H), Image.NEAREST, box=z)
    s = tuple(round(v) for v in view_of(SCREEN, z))
    hw.paste(screen.resize((s[2] - s[0], s[3] - s[1]), Image.BILINEAR), s[:2])
    return hw

def draw_hook(scene, t):
    hk = scene['hook']
    u = (t - hk['full_end']) / hk['pull1']
    if u < 0:
        return cam_look(scene, t)
    img = monitor_feed(scene, t)
    if u < 1:  # pull-back 1: the camera frame shrinks into the terminal's window, turning amber as it lands
        u = smooth(u)
        c = tuple(round(v) for v in lerp_box((0, 0, W, H), HOOK_WIN, u))
        x0, y0, x1, y1 = view_of(c, lerp_box((0, 0, W, H), HOOK_COVER, u))
        src = (max(0, x0), max(0, y0), min(W, x1), min(H, y1))  # c is rounded: may poke out by a fraction
        cam = cam_look(scene, t).resize((c[2] - c[0], c[3] - c[1]), Image.BILINEAR, box=src)
        img.paste(Image.blend(cam, img.crop(c), u * u), c[:2])
        return img
    # pull-back 2: the terminal is the monitor on the console (the disk intro's zoom, reversed)
    z = lerp_box(SCREEN, (0, 0, W, H), smooth((t - hk['full_end'] - hk['pull1']) / hk['pull2']))
    return on_monitor(draw_hardware(scene, t), img, z)

def glitch_level(scene, t):
    g = 0.0
    for e in scene['events']:
        if e.get('glitch'):
            a = t - e['t']
            if 0 <= a < 0.22:
                g = max(g, e['glitch'] * (1 - a / 0.22) ** 0.5)
    if 'crash' in scene:
        c0, cd = scene['crash']
        if c0 <= t < c0 + cd:
            g = max(g, 0.6 + 0.4 * (t - c0) / cd)
    return g

def static_level(scene, t):
    s = 0.0
    if not scene.get('fade_in') and not scene.get('credits'):
        s = max(s, 1 - t / 0.22) if t < 0.22 else s
    if not scene.get('no_out'):
        te = scene['dur'] - 0.28
        if t > te:
            s = max(s, (t - te) / 0.28)
    if 'crash' in scene:
        c0, cd = scene['crash']
        if c0 + cd - 0.25 <= t < c0 + cd:
            s = max(s, 0.85)
    return min(1.0, s)

def cam_post(a, t, frame, grain=6, fade=0.5):
    """A camera, not a screen: grain + vignette only, fading in from black over the first fade s."""
    a = a + NOISE[frame % 10] * grain
    if t < fade:
        a *= t / fade
    return np.clip(a * VIG, 0, 255).astype(np.uint8)

def post(img, scene, t, frame):
    if 'hook' in scene:  # a camera throughout (draw_hook gives the terminal its CRT look), static flick at the cut
        flick = max(0.0, 1 - abs(t - scene['hook']['full_end']) / 0.12)
        return cam_post(np.asarray(img).astype(np.float32), t, frame, 6 + 60 * flick)
    if 'disk' in scene and t < DISK['on']:  # hardware view
        return cam_post(np.asarray(img).astype(np.float32), t, frame, fade=0 if 'after' in scene['disk'] else 0.5)
    if 'disk' in scene and 'after' in scene['disk'] and t < DISK['on'] + 0.3:  # the camera's vignette fades as the zoom lands
        return (crt_post(img, scene, t, frame) * VIG ** (1 - smooth((t - DISK['on']) / 0.3))).astype(np.uint8)
    return crt_post(img, scene, t, frame)

def crt_post(img, scene, t, frame):
    """The screen look: bloom, grimy background, refresh band, scanlines, glitches, static, barrel, vignette."""
    rng = np.random.default_rng(frame * 31 + hash(scene['name']) % 1000)
    a = np.asarray(img).astype(np.float32)
    small = img.reduce(4).filter(ImageFilter.GaussianBlur(2.5)).resize((W, H), Image.BILINEAR)
    a = a + 1.1 * np.asarray(small).astype(np.float32)
    a += BGTEX * np.array(THEME['bg'], np.float32)
    # rolling refresh band
    yb = (t * 140 + scene['offset'] * 140) % (H + 300) - 150
    band = np.exp(-((np.arange(H) - yb) / 60.0) ** 2)[:, None, None] * 14
    a += band * np.array(THEME['tint'], np.float32)
    a *= SCAN
    a *= 0.965 + 0.035 * rng.random()
    g = glitch_level(scene, t)
    a += NOISE[frame % 10] * (7 + 70 * g)
    if g > 0.05:
        for _ in range(int(3 + 10 * g)):
            y = int(rng.integers(0, H)); hh = int(rng.integers(3, 45))
            dx = int(rng.integers(-80, 80) * g)
            a[y:y + hh] = np.roll(a[y:y + hh], dx, axis=1)
        sh = int(3 + 9 * g)
        a[:, :, 0] = np.roll(a[:, :, 0], sh, axis=1)
        a[:, :, 2] = np.roll(a[:, :, 2], -sh, axis=1)
    s = static_level(scene, t)
    if scene.get('fade_in') and t < 0.5:
        a *= t / 0.5
    if scene.get('credits'):
        a *= min(1.0, t / 0.6)
        if t > scene['dur'] - 0.8:
            a *= max(0.0, (scene['dur'] - t) / 0.8)
    if s > 0:
        st = rng.random((H, 1, 1)).astype(np.float32) * 0.6 + rng.random((H, W, 1)).astype(np.float32) * 0.6
        st = st * 230 * np.array(THEME['tint'], np.float32)
        a = a * (1 - s) + st * s
    a = a[MAPY, MAPX]
    a[OUTSIDE] = 0
    a *= VIG
    if 'disk' in scene and 'after' not in scene['disk'] and t < DISK['on'] + 0.35:  # CRT power-on: a bright line opening out from the middle
        u = smooth((t - DISK['on']) / 0.35)
        band = (np.abs(np.arange(H) - H / 2) < 2 + u * H / 2)[:, None, None]
        a = (a * (1 + 1.5 * (1 - u)) + 160 * (1 - u) * np.array(THEME['tint'], np.float32)) * band * VIG
    return np.clip(a, 0, 255).astype(np.uint8)

def frame_at(scene, t, frame):
    if 'hook' in scene:
        return post(draw_hook(scene, t), scene, t, frame)
    if 'disk' in scene:
        img = draw_hardware(scene, t) if t < DISK['on'] else draw_desktop(scene, t)
        return post(img, scene, t, frame)
    return post(draw_text_layer(scene, t, frame), scene, t, frame)

def assign_offsets(S):
    off = 0.0
    for s in S:
        s['offset'] = off
        off += round(s['dur'] * FPS) / FPS
    return off

def render_scene(s, outdir):
    n = int(round(s['dur'] * FPS))
    tmp = os.path.join(outdir, s['name'] + '.tmp.mp4')
    fin = os.path.join(outdir, s['name'] + '.mp4')
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                          '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-', '-c:v', 'libx264',
                          '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp],
                         stdin=subprocess.PIPE)
    base = int(round(s['offset'] * FPS))
    for i in range(n):
        p.stdin.write(frame_at(s, i / FPS, base + i).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit('ffmpeg failed on ' + s['name'])
    os.replace(tmp, fin)
    return fin

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    topic = find_topic(sys.argv[1])
    cfg, S = load_scenes(topic)
    total = assign_offsets(S)
    mode, args = sys.argv[2], sys.argv[3:]
    build = topic / 'build'
    build.mkdir(exist_ok=True)
    if mode == 'info':
        for s in S:
            print('%-4s %-10s dur %6.2f  at %6.2f  type speed x%.2f%s' % (s['name'], s['type'], s['dur'], s['offset'], 1 / s['fit'],
                  '  <- lots of text for this line, consider trimming' if s['fit'] < 0.6 else ''))
        print('total', round(total, 2))
    elif mode == 'stills':
        (build / 'stills').mkdir(exist_ok=True)
        for spec in args:
            name, tt = spec.split('@')
            s = [x for x in S if x['name'] == name][0]
            tt = float(tt) if tt != 'end' else s['dur'] - 0.5
            Image.fromarray(frame_at(s, tt, int((s['offset'] + tt) * FPS))).save(build / 'stills' / ('%s_%.1f.png' % (name, tt)))
    elif mode in ('render', 'all'):
        names = args or [s['name'] for s in S]
        for s in S:
            if s['name'] in names:
                print('rendering', s['name'], flush=True)
                render_scene(s, str(build))
    if mode == 'all':
        from terminal_audio import make_audio
        make_audio(S, total, build / 'audio.wav')
        (build / 'list.txt').write_text(''.join("file '%s.mp4'\n" % s['name'] for s in S), encoding='utf-8')
        out = topic / 'result' / cfg['output']
        out.parent.mkdir(exist_ok=True)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(build / 'list.txt'),
                        '-i', str(build / 'audio.wav'), '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-crf', '26',
                        '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                        # streaming-level loudness; one-pass loudnorm can overshoot TP when the mix peaks near 0 dB, so limit after it
                        '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.79:level=false', '-ar', '48000',
                        '-c:a', 'aac', '-b:a', '160k', '-shortest',
                        '-movflags', '+faststart', str(out)], check=True)
        print('wrote', out)
