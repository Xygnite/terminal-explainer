"""Synth sound bed + voice-over mix for terminal_render scenes. Called by `terminal_render.py <topic> all`."""
import numpy as np, wave
from scipy.signal import butter, lfilter, resample_poly, fftconvolve
from scipy.io import wavfile

SR = 48000
rng = np.random.default_rng(11)

def bp(x, lo, hi):
    b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], btype='band')
    return lfilter(b, a, x).astype(np.float32)

def lp(x, f):
    b, a = butter(2, f / (SR / 2))
    return lfilter(b, a, x).astype(np.float32)

def hp(x, f):
    b, a = butter(2, f / (SR / 2), btype='high')
    return lfilter(b, a, x).astype(np.float32)

def add(buf, sig, at):
    i = int(at * SR)
    if i < 0:
        sig, i = sig[-i:], 0
    if i >= len(buf): return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[:j - i]

def env(n, attack=0.002, release=0.05):
    e = np.ones(n, np.float32)
    a = max(1, int(attack * SR)); r = max(1, int(release * SR))
    e[:a] = np.linspace(0, 1, a); e[-r:] *= np.linspace(1, 0, r)
    return e

def click():
    n = int(0.012 * SR)
    c = rng.normal(0, 1, n).astype(np.float32) * np.exp(-np.linspace(0, 9, n)).astype(np.float32)
    return bp(c, 1500, 6000) * (0.10 + 0.06 * rng.random())

def tone(f, d, amp, square=True):
    n = int(d * SR); x = np.arange(n) / SR
    s = np.sign(np.sin(2 * np.pi * f * x)) if square else np.sin(2 * np.pi * f * x)
    return (lp(s.astype(np.float32), 3500) * amp * env(n, 0.003, 0.02))

def static(d, amp):
    n = int(d * SR)
    s = rng.normal(0, 1, n).astype(np.float32)
    s *= (0.6 + 0.4 * (rng.random(n // 400 + 1).repeat(400)[:n] > 0.4)).astype(np.float32)
    return bp(s, 400, 8000) * amp * env(n, 0.005, 0.04)

# small dark room: decaying noise, ~0.3 s
_n = int(0.3 * SR)
IR = lp(rng.normal(0, 1, _n).astype(np.float32) * np.exp(-np.linspace(0, 8, _n)).astype(np.float32), 3000)
IR /= np.sqrt((IR ** 2).sum())

def crush(x, bits, rate):
    """Bit-depth and sample-rate reduction (sample-and-hold)."""
    if rate:
        step = SR / rate
        x = x[(np.floor(np.arange(len(x)) / step) * step).astype(int)]
    if bits:
        q = 2 ** (bits - 1)
        x = np.round(x * q) / q
    return x.astype(np.float32)

def fade_win(n, f=0.003):
    w = np.ones(n, np.float32); k = min(n // 2, max(1, int(f * SR)))
    w[:k] = np.linspace(0, 1, k); w[-k:] = np.linspace(1, 0, k)
    return w

def voice_fx(path, pitch=0.0, highpass=120, lowpass=6000, drive=1.8, room=0.12, noise_db=None,
             crush_bits=0, crush_rate=0, glitch=1.0, seed=0,
             stutter=0.0, stutter_len=0.09, stutter_repeats=3,
             dropout=0.0, dropout_len=0.06, burst=0.0, burst_len=0.15):
    """Voice post-FX; every argument can be set in styles/voices/<style>.json "post".

    pitch          semitones (negative = lower)
    highpass/lowpass  band limits in Hz;  drive = saturation;  room = reverb amount
    noise_db       steady noise floor under the voice, dB below speech level (e.g. -36); None = off
    crush_bits/crush_rate  constant bit-crush (e.g. 8 bits, 11025 Hz); 0 = off
    Glitches, in events per second of speech, all multiplied by `glitch` (per-scene amount):
    stutter        repeat a short slice ("re-re-repeat"): stutter_len s, up to stutter_repeats copies
    dropout        signal drops out for ~dropout_len s
    burst          short burst of heavy bit-crush, ~burst_len s
    seed           makes glitch placement repeatable (the renderer passes the segment number)
    """
    sr, x = wavfile.read(path)
    x = x.astype(np.float32)  # scale doesn't matter: normalised below
    if x.ndim > 1: x = x.mean(1)
    x = resample_poly(x, SR, sr).astype(np.float32)
    if pitch:
        import librosa
        x = librosa.effects.pitch_shift(x, sr=SR, n_steps=pitch).astype(np.float32)
    x = lp(hp(x, highpass), lowpass)
    x = x / (np.abs(x).max() + 1e-9)
    x = np.tanh(x * drive) / np.tanh(drive)
    if crush_bits or crush_rate:
        x = crush(x, crush_bits, crush_rate)
    wet = fftconvolve(x, IR)[:len(x)].astype(np.float32)
    x = x + room * wet * (np.sqrt((x ** 2).mean()) / (np.sqrt((wet ** 2).mean()) + 1e-9))

    g = np.random.default_rng(seed)
    voiced = np.flatnonzero(lp(np.abs(x), 10) > 0.05 * np.abs(x).max())
    secs = len(voiced) / SR
    def picks(rate, length):
        n = g.poisson(rate * glitch * secs) if len(voiced) else 0
        return [(int(voiced[g.integers(len(voiced))]), int(length * SR * g.uniform(0.7, 1.3))) for _ in range(n)]
    for t, L in picks(dropout, dropout_len):
        x[t:t + L] *= 1 - fade_win(len(x[t:t + L]))
    for t, L in picks(burst, burst_len):
        seg = x[t:t + L]
        w = fade_win(len(seg), 0.005)
        x[t:t + L] = seg * (1 - w) + crush(seg * 1.5, 4, 3000) * w
    for t, L in sorted(picks(stutter, stutter_len), reverse=True):  # back to front: inserts don't shift later picks
        sl = x[t:t + L] * fade_win(len(x[t:t + L]))
        x = np.concatenate([x[:t]] + [sl] * int(g.integers(2, stutter_repeats + 1)) + [x[t:]])

    if noise_db is not None:
        level = np.sqrt((x[voiced] ** 2).mean()) * 10 ** (noise_db / 20) if len(voiced) else 0
        n = g.normal(0, 1, len(x)).astype(np.float32)
        n = lp(n, 1500) * 2 + hp(n, 4000) * 0.3  # low-heavy room tone, like sample2's floor
        x = x + n / (np.sqrt((n ** 2).mean()) + 1e-9) * level * fade_win(len(x), 0.05)
    return x / np.abs(x).max() * 0.8

def thump(f=55, d=0.4, amp=0.25):
    n = int(d * SR)
    return (np.sin(2 * np.pi * f * np.arange(n) / SR) * np.exp(-np.linspace(0, 6, n)) * amp).astype(np.float32)

def disk_cues(sfx, T, off, T_disk={}):
    """Sounds for the disk intro; T = the scene's timeline (DISK in terminal_render.py)."""
    at = lambda k: off + T[k]
    add(sfx, click() * 1.5, at('reach'))  # disk edge touches the slot
    n = int((T['ins1'] - T['reach'] - 0.3) * SR)  # plastic sliding into the slot
    add(sfx, bp(rng.normal(0, 1, n).astype(np.float32), 600, 3000) * np.sin(np.linspace(0, np.pi, n)).astype(np.float32) * 0.05, at('reach') + 0.3)
    add(sfx, thump(75, 0.25, 0.35), at('ins1')); add(sfx, click() * 3, at('ins1'))  # clunk
    add(sfx, click() * 1.5, at('led'))
    if 'after' not in T_disk:  # after a hook the screen is already on
        add(sfx, thump(), at('on')); add(sfx, static(0.35, 0.3), at('on'))  # CRT power-on
    n = int((T['load1'] - T['load0']) * SR)  # drive motor + head seeks
    motor = lp(np.sign(np.sin(2 * np.pi * 90 * np.arange(n) / SR)).astype(np.float32), 400) * 0.05 * env(n, 0.05, 0.1)
    add(sfx, motor, at('load0'))
    for q in np.arange(T['load0'], T['load1'] - 0.1, 0.11):
        add(sfx, click() * 2, off + q + rng.random() * 0.04)
    for k in ('load0', 'mount'):
        add(sfx, tone(1250, 0.07, 0.07), at(k))
    for k, dt in (('ok', 0), ('dbl', 0), ('dbl', 0.15), ('open', 0), ('open', 0.15)):  # mouse clicks
        add(sfx, click() * 2.5, at(k) + dt)
    add(sfx, tone(900, 0.05, 0.05), at('win')); add(sfx, tone(1400, 0.05, 0.05), at('win') + 0.06)

def hook_cues(sfx, h, off):
    """Hook opener: camera room tone, static flicks at each pull-back, relay clicks as the terminal lands."""
    n = int(h['full_end'] * SR)
    add(sfx, bp(rng.normal(0, 1, n).astype(np.float32), 80, 600) * 0.03, off)
    add(sfx, static(0.3, 0.35), off + h['full_end'])
    add(sfx, static(0.3, 0.35), off + h['full_end'] + h['pull1'])
    add(sfx, click() * 2, off + h['full_end'] + h['pull1'] * 0.8)

def make_audio(S, total, path):
    N = int(total * SR) + SR
    t = np.arange(N) / SR
    sfx = np.zeros(N, np.float32)
    voice = np.zeros(N, np.float32)
    keys = np.zeros(N, np.float32)  # typing clicks: ducked harder than the bed

    # --- bed: mains hum + drone + hiss
    lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t)
    bed = (0.030 * np.sin(2 * np.pi * 50 * t) + 0.018 * np.sin(2 * np.pi * 100 * t + 1)
           + 0.010 * np.sin(2 * np.pi * 150 * t)
           + (0.035 + 0.03 * lfo) * np.sin(2 * np.pi * 41 * t + 2 * np.sin(2 * np.pi * 0.3 * t))
           + 0.022 * np.sin(2 * np.pi * 61.7 * t))
    bed = bed.astype(np.float32) + bp(rng.normal(0, 1, N).astype(np.float32), 2000, 9000) * 0.018
    # cut bed at SIGNAL LOST (first clearing event), keep only faint hum after
    cut = np.ones(N, np.float32)
    clears = [s['offset'] + e['t'] for s in S for e in s['events'] if e.get('clear')]
    if clears:
        cut[int(min(clears) * SR):] = 0.18
    for s in S:
        if 'disk' in s:  # the room is quieter until the terminal powers on
            cut[:int((s['offset'] + s['disk']['tl']['on']) * SR)] = 0.4
    sfx += bed * cut

    for s in S:
        off = s['offset']
        for e in s['events']:
            T = off + e['t']
            txt = e['text']
            if isinstance(txt, str) and txt != '__image__' and e['speed']:
                for k in range(len(txt)):
                    if txt[k] != ' ':
                        add(keys, click(), T + k / e['speed'])
            if e.get('beep') == 'hi':
                add(sfx, tone(1250, 0.07, 0.07), T)
            elif e.get('beep') == 'warn':
                add(sfx, tone(440, 0.12, 0.08), T); add(sfx, tone(440, 0.12, 0.08), T + 0.2)
            elif e.get('beep') == 'alarm':
                for q in range(4):
                    add(sfx, tone(720 if q % 2 == 0 else 520, 0.16, 0.08), T + q * 0.2)
            if e.get('glitch'):
                add(sfx, static(0.22, 0.35 * e['glitch']), T)
            if txt == '__image__':
                for q in range(14):  # data-loading chirps
                    add(sfx, tone(2000 + 300 * (q % 5), 0.03, 0.03), T + q * 0.2)
            if e.get('clear'):
                add(sfx, tone(1000, 1.2, 0.05, square=False), T + 0.05)  # flatline tone
        if not s.get('fade_in') and not s.get('credits'):
            add(sfx, static(0.24, 0.30), off - 0.26)
        if 'crash' in s:
            c0, cd = s['crash']
            add(sfx, static(cd, 0.45), off + c0)
        if 'voice_audio' in s:
            add(voice, s['voice_audio'], off + s['voice_at'])
        if 'disk' in s:
            disk_cues(sfx, s['disk']['tl'], off, s['disk'])
        if 'hook' in s:
            hook_cues(sfx, s['hook'], off)

    if not any('disk' in s for s in S):
        add(sfx, thump(), 0.02)  # power-on thump (an intro has its own at power-on)

    # while the voice speaks: bed and effects down ~6 dB, typing clicks down ~20 dB
    speaking = np.clip(lp(np.abs(voice), 4) / 0.03, 0, 1)
    out = np.tanh(sfx * 1.3) * 0.85 * (1 - 0.5 * speaking) + keys * 0.6 * (1 - 0.9 * speaking) + voice
    out = out[:int(total * SR)]
    fade = int(0.8 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)
    out /= max(1.0, np.abs(out).max() / 0.97)
    pcm = (out * 32767).astype(np.int16)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.stack([pcm, pcm], 1).tobytes())
    n_voice = sum('voice_audio' in s for s in S)
    assert not n_voice or np.abs(voice).max() > 0, 'voice lines loaded but the voice track is silent'
    print('audio', round(len(out) / SR, 2), 's,', n_voice, 'voice lines ->', path)
