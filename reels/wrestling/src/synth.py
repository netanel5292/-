# Original synthesized track: 150 BPM, dark driving beat. numpy only. No samples, no copyrighted material.
import numpy as np, wave, sys
SR = 44100
BPM = 150.0; BEAT = 60.0 / BPM; BAR = 4 * BEAT
TOTAL = 56 * BEAT + 1.2
N = int(TOTAL * SR)
rng = np.random.default_rng(7)
L = np.zeros(N); Rr = np.zeros(N)
def add(buf_l, buf_r, sig, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= N or i < 0: return
    n = min(len(sig), N - i)
    buf_l[i:i+n] += sig[:n] * gain * (1 - max(pan, 0)); buf_r[i:i+n] += sig[:n] * gain * (1 + min(pan, 0))
def env(n, a=0.002, d=0.2, curve=4.0):
    t = np.arange(n) / SR
    e = np.exp(-t / d * curve / 4.0)
    na = max(int(a * SR), 1); e[:na] *= np.linspace(0, 1, na)
    return e
def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); s = 0.0
    b = 1 - a
    for i in range(len(x)):
        s = b * x[i] + a * s; y[i] = s
    return y
def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); m = np.ones_like(f)
    if lo: m *= 1 / (1 + (lo / np.maximum(f, 1e-9)) ** 6)
    if hi: m *= 1 / (1 + (f / hi) ** 6)
    return np.fft.irfft(X * m, len(x))
def kick(dur=0.32, f0=210, f1=52, punch=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.028)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t / 0.085)
    knock = np.sin(2 * np.pi * 165 * t) * np.exp(-t / 0.022) * 0.7
    click = fft_filter(rng.standard_normal(n), lo=1800, hi=9000) * np.exp(-t / 0.006) * 0.9
    return np.tanh((s * 1.3 + knock + click * punch) * 1.5) * 0.8
def sub(freq, dur, slide=0.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = freq * (1 + slide * np.exp(-t / 0.05))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = 0.55 * np.sin(ph)
    for k in range(2, 13): s += np.sin(k * ph) / k ** 0.9
    e = np.minimum(1, t / 0.008) * np.exp(-t / (dur * 0.9)) * np.minimum(1, (dur - t) / 0.02)
    cut = 500 + 1500 * np.exp(-t / 0.09)
    y = np.empty(n); st = 0.0
    a = np.exp(-2 * np.pi * cut / SR)
    for i in range(n):
        st = (1 - a[i]) * s[i] + a[i] * st; y[i] = st
    return np.tanh(y * e * 1.6) * 0.55
def clap(dur=0.28):
    n = int(dur * SR); t = np.arange(n) / SR
    noise = fft_filter(rng.standard_normal(n), lo=900, hi=7500)
    e = np.zeros(n)
    for off in (0.0, 0.011, 0.022, 0.034):
        k = int(off * SR); e[k:] += np.exp(-(t[:n-k]) / 0.012) * 0.6
    e += np.exp(-t / 0.09) * 0.5 * (t > 0.034)
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.05) * 0.35
    return np.tanh((noise * e + body) * 1.3)
def hat(dur=0.05, bright=9000):
    n = int(dur * SR); t = np.arange(n) / SR
    return fft_filter(rng.standard_normal(n), lo=bright) * np.exp(-t / (dur / 4.0))
def openhat(dur=0.22):
    n = int(dur * SR); t = np.arange(n) / SR
    return fft_filter(rng.standard_normal(n), lo=7000) * np.exp(-t / 0.07)
def bell(freq, dur=0.5, bright=1.0):
    # metallic pluck (cowbell-ish): two detuned squares band-limited + fm
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.zeros(n)
    for k, a in ((1, 1.0), (2, 0.7 * bright), (3, 0.5 * bright), (4, 0.36 * bright), (5, 0.25 * bright), (6, 0.2 * bright), (8, 0.12 * bright)):
        s += a * np.sin(2 * np.pi * freq * k * t + 0.25 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t / 0.05)) * np.exp(-t * (k - 1) * 1.6)
    return s * np.exp(-t / (dur / 3.0)) * np.minimum(1, t / 0.002) * 0.3
def pad(freqs, dur):
    n = int(dur * SR); t = np.arange(n) / SR; s = np.zeros(n)
    for f in freqs:
        for det in (-0.006, 0.0, 0.007):
            ph = 2 * np.pi * f * (1 + det) * t + rng.uniform(0, 6.28)
            s += np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)
    e = np.minimum(1, t / 0.5) * np.minimum(1, (dur - t) / 0.6)
    return fft_filter(s, hi=3000) * e / (len(freqs) * 3) * 1.6
def stab(freqs, dur=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; s = np.zeros(n)
    for f in freqs:
        for det in (-0.004, 0.005):
            ph = 2 * np.pi * f * (1 + det) * t
            for k in range(1, 11): s += np.sin(k * ph) / k
    e = np.minimum(1, t / 0.004) * np.exp(-t / 0.16)
    return fft_filter(s, lo=150, hi=4500) * e / (len(freqs) * 2) * 0.5
def riser(dur, f_lo=300, f_hi=9000):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n); out = np.zeros(n); blk = 2048
    for i in range(0, n, blk):
        seg = x[i:i+blk]
        if len(seg) < 64: break
        p = (i + len(seg) / 2) / n
        fc = f_lo * (f_hi / f_lo) ** p
        X = np.fft.rfft(seg); f = np.fft.rfftfreq(len(seg), 1 / SR)
        X *= np.exp(-0.5 * ((np.log(np.maximum(f, 1)) - np.log(fc)) / 0.35) ** 2)
        out[i:i+len(seg)] = np.fft.irfft(X, len(seg))
    return out * (t / dur) ** 2
def impact(dur=1.6):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 38 + 70 * np.exp(-t / 0.06); ph = 2 * np.pi * np.cumsum(f) / SR
    boom = (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph)) * np.exp(-t / 0.30)
    crash = fft_filter(rng.standard_normal(n), lo=1500, hi=11000) * np.exp(-t / 0.35) * 0.8
    return np.tanh(boom * 1.8) * 0.9 + crash
def whoosh(dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR
    x = fft_filter(rng.standard_normal(n), lo=500, hi=6000)
    return x * np.sin(np.pi * t / dur) ** 2
def thud(dur=0.3):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 55 + 90 * np.exp(-t / 0.02); ph = 2 * np.pi * np.cumsum(f) / SR
    return np.tanh(np.sin(ph) * np.exp(-t / 0.09) * 2.0) + fft_filter(rng.standard_normal(n), lo=300, hi=2500) * np.exp(-t / 0.02) * 0.5

# --- arrangement (bars are 1.6 s) ---
# key: F minor. notes (Hz)
F1, Ab1, Bb1, C2, Eb2 = 87.31, 103.83, 116.54, 130.81, 155.56
F4, G4, Ab4, Bb4, C5, Eb5, F5 = 349.23, 392.0, 415.3, 466.16, 523.25, 622.25, 698.46
bassline = [F1, F1, Ab1, Eb2 / 2 * 1.0]  # per bar root
CH = {F1: [174.61, 207.65, 261.63], Ab1: [207.65, 261.63, 311.13], Eb2 / 2: [155.56, 196.0, 233.08]}
mel = [  # 16 sixteenth steps per bar, 0 = rest ; 2-bar phrase
 [F5, 0, 0, Eb5, 0, 0, C5, 0, Eb5, 0, 0, C5, 0, Ab4, 0, 0],
 [Bb4, 0, 0, C5, 0, 0, Ab4, 0, G4, 0, 0, Ab4, 0, C5, 0, Eb5],
]
drums = np.zeros(N); dl = np.zeros(N); dr = np.zeros(N)
bass = np.zeros(N); ml = np.zeros(N); mr = np.zeros(N); fxl = np.zeros(N); fxr = np.zeros(N); padb = np.zeros(N)
K = kick(); C = clap(); H = hat(); OH = openhat()
def bar_t(b): return b * BAR
S16 = BEAT / 4
SECT = {0: 'intro', 1: 'build', 2: 'build2', 3: 'drop', 4: 'drop', 5: 'drop', 6: 'drop', 7: 'break', 8: 'break', 9: 'drop', 10: 'drop', 11: 'out', 12: 'out', 13: 'out'}
for b in range(14):
    t0 = bar_t(b); sec = SECT[b]; root = bassline[b % 4]
    # melody
    if sec in ('intro', 'build', 'build2', 'drop', 'break', 'out'):
        ph = mel[b % 2]
        for i, f in enumerate(ph):
            if not f: continue
            g = {'intro': 0.5, 'build': 0.6, 'build2': 0.7, 'drop': 0.85, 'break': 0.55, 'out': 0.6}[sec]
            br = 0.5 if sec in ('intro', 'break') else 1.0
            s = bell(f, 0.45, br)
            add(ml, mr, s, t0 + i * S16, g, pan=0.25 * (1 if i % 2 else -1))
            add(ml, mr, s, t0 + i * S16 + 3 * S16, g * 0.28, pan=-0.4 * (1 if i % 2 else -1))  # echo
    # drums + bass
    if sec == 'intro':
        add(dl, dr, K, t0, 0.9); add(bass, bass, sub(root, 1.5, 0.3), t0, 0.5)
    elif sec in ('build', 'build2'):
        for q in range(4): add(dl, dr, K, t0 + q * BEAT, 0.8)
        steps = 8 if sec == 'build' else 16
        for i in range(steps): add(dl, dr, H, t0 + i * (BAR / steps), 0.16 + 0.1 * i / steps, pan=0.2)
        add(bass, bass, sub(root, BAR * 0.95, 0.2), t0, 0.5)
        if sec == 'build2':
            for i in range(8): add(dl, dr, C, t0 + BAR / 2 + i * (BAR / 16), 0.25 + 0.06 * i)
    elif sec == 'drop':
        pat_k = [0, 0.75, 1.5, 2.0, 2.75, 3.5]
        for q in pat_k: add(dl, dr, K, t0 + q * BEAT, 1.0)
        for q in (1, 3): add(dl, dr, C, t0 + q * BEAT, 1.0)
        for i in range(16):
            g = 0.42 if i % 4 == 2 else 0.24
            add(dl, dr, H, t0 + i * S16, g, pan=0.25 if i % 2 else -0.15)
        add(dl, dr, OH, t0 + 3.5 * BEAT, 0.3, pan=0.2)
        for q in (0, 0.75, 1.5, 2.5, 3.25):
            add(ml, mr, stab(CH[root]), t0 + q * BEAT, 0.5, pan=-0.15)
        if b % 2 == 1:  # hat roll end of every 2nd bar
            for i in range(6): add(dl, dr, hat(0.03), t0 + 3 * BEAT + i * BEAT / 6, 0.13 + 0.03 * i)
        for q, d, sl in ((0, 0.7, 0.4), (0.75, 0.7, 0.0), (1.5, 0.45, 0.0), (2.0, 0.7, 0.4), (2.75, 0.7, 0.0), (3.5, 0.45, 0.0)):
            add(bass, bass, sub(root if q < 2.7 else root * 1.189, d * BEAT * 1.1, sl), t0 + q * BEAT, 0.62)
    elif sec == 'break':
        add(padb, padb, pad([root * 4, root * 4 * 1.189, root * 4 * 1.498], BAR + 0.5), t0, 0.5)
        add(bass, bass, sub(root, BAR * 0.95, 0.0), t0, 0.42)
        for q in (0, 2): add(dl, dr, K, t0 + q * BEAT, 0.55)
        for i in range(4): add(dl, dr, H, t0 + (i + 0.5) * BEAT, 0.1, pan=0.2)
    elif sec == 'out':
        for q in (0, 1.5, 2.0, 3.5) if b < 13 else (0,): add(dl, dr, K, t0 + q * BEAT, 0.8)
        if b < 13:
            for q in (1, 3): add(dl, dr, C, t0 + q * BEAT, 0.5)
            for i in range(8): add(dl, dr, H, t0 + i * BEAT / 2, 0.12, pan=0.2)
        add(bass, bass, sub(root, BAR * 0.95, 0.2), t0, 0.5)
        add(padb, padb, pad([root * 4, root * 4 * 1.498], BAR + 0.4), t0, 0.3)
# FX: risers into the drop (bar 3), back in (bar 9), CTA (bar 11); impacts on those downbeats
for b, d in ((3, 2.4), (9, 1.6), (11, 1.2)):
    r = riser(d); add(fxl, fxr, r, bar_t(b) - d, 0.35)
for b, g in ((0, 0.6), (3, 1.0), (9, 0.75), (11, 0.9)):
    add(fxl, fxr, impact(), bar_t(b), g)
# sfx synced to the picture: whoosh before cuts, thud on the big moments (times in seconds)
for t in (1.6, 3.2, 4.8, 5.6, 6.4, 8.0, 8.8, 9.6, 14.4, 16.0): add(fxl, fxr, whoosh(), t - 0.22, 0.16, pan=0.2)
for t, g in ((7.72, 0.6), (8.55, 0.4)): add(fxl, fxr, thud(), t, g)
# sidechain: duck bass/pad/melody under kicks
kick_env = np.abs(dl) + np.abs(dr)
duck = 1 - 0.55 * np.clip(onepole_lp(np.clip(kick_env, 0, 1), 12.0) * 3, 0, 1)
bass *= duck; padb *= duck
mixL = dl * 0.9 + bass * 0.55 + ml * 1.25 + padb * 0.9 + fxl * 0.8
mixR = dr * 0.9 + bass * 0.55 + mr * 1.25 + padb * 0.9 + fxr * 0.8
mixL = fft_filter(mixL, lo=38); mixR = fft_filter(mixR, lo=38)
# fade out tail
t = np.arange(N) / SR
end = 56 * BEAT
fade = np.clip((end + 1.0 - t) / 1.4, 0, 1) ** 1.5
mixL *= fade; mixR *= fade
st = np.stack([mixL, mixR], 1)
st = np.tanh(st * 0.9) ; st = st / np.max(np.abs(st)) * 0.92
w = wave.open(sys.argv[1], 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((st * 32767).astype('<i2').tobytes()); w.close()
print('ok', TOTAL, 'sec; peak', float(np.max(np.abs(st))), 'rms', float(np.sqrt(np.mean(st**2))))
