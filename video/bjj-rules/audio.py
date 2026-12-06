# Builds the sound-effects track (WAV) from audio-events.json written by render.js.
import json, sys, wave
import numpy as np
SR = 44100
ev = json.load(open(sys.argv[1])); total = ev['total']
buf = np.zeros(int(SR * (total + 0.5)), dtype=np.float64)
rng = np.random.default_rng(3)
def t(d): return np.arange(int(SR * d)) / SR
def env(x, a=0.005, r=0.05):
    n = len(x); e = np.ones(n); na = max(1, int(SR * a)); nr = max(1, int(SR * r))
    e[:na] = np.linspace(0, 1, na); e[-nr:] *= np.linspace(1, 0, nr); return x * e
def tone(f, d, decay=6.0, harm=(1.0, .35, .12)):
    x = t(d); return sum(a * np.sin(2 * np.pi * f * (i + 1) * x) for i, a in enumerate(harm)) * np.exp(-decay * x)
def add(at, x, g=1.0):
    i = int(SR * at); x = x[:max(0, len(buf) - i)]; buf[i:i + len(x)] += g * x
def lowpass(x, k):  # one-pole
    y = np.empty_like(x); acc = 0.0
    for i, v in enumerate(x): acc += k * (v - acc); y[i] = acc
    return y
def whoosh():
    d = .28; x = rng.standard_normal(int(SR * d)); x = lowpass(x, .18) - lowpass(x, .02)
    e = np.sin(np.pi * t(d) / d) ** 2; return x * e * 0.9
def ding_ok():   # bright two-note chime
    x = np.zeros(int(SR * .9)); a = env(tone(880, .5, 7), r=.1); b = env(tone(1318.5, .75, 5.5), r=.15)
    x[:len(a)] += a; i = int(SR * .11); x[i:i + len(b)] += b; return x * .5
def buzz_no():   # low double buzzer
    d = .2; x = t(d); one = env((np.sign(np.sin(2 * np.pi * 138 * x)) * .5 + np.sin(2 * np.pi * 69 * x) * .5), a=.004, r=.03)
    one = lowpass(one, .25); out = np.zeros(int(SR * .5)); out[:len(one)] += one; i = int(SR * .26); out[i:i + len(one)] += one[:len(out) - i]; return out * .75
def blip_mix():  # neutral: mid tone then lower-mid tone
    x = np.zeros(int(SR * .7)); a = env(tone(659.3, .28, 9), r=.06); b = env(tone(554.4, .45, 7), r=.1)
    x[:len(a)] += a; i = int(SR * .14); x[i:i + len(b)] += b; return x * .5
def tap():
    d = .07; x = rng.standard_normal(int(SR * d)) * np.exp(-60 * t(d)); return lowpass(x, .3) * 1.1 + tone(190, d, 45, (1,)) * .8
def slam():
    d = .7; x = t(d); f = 95 * np.exp(-5 * x) + 38; ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-6.5 * x); n = lowpass(rng.standard_normal(len(x)), .12) * np.exp(-16 * x); return (body * 1.2 + n * 1.4)
def whistle():
    d = .55; x = t(d); vib = 1 + .012 * np.sin(2 * np.pi * 38 * x); ph = 2 * np.pi * np.cumsum(2550 * vib) / SR
    return env(np.sin(ph) + .25 * np.sin(2 * ph), a=.02, r=.08) * .22
def chord(fs, d=1.6):
    x = np.zeros(int(SR * d))
    for k, f in enumerate(fs): n = env(tone(f, d - k * .07, 3.2), r=.3); i = int(SR * k * .07); x[i:i + len(n)] += n
    return x * .3
SND = {'whoosh': (whoosh, .22), 'ok': (ding_ok, .8), 'no': (buzz_no, .8), 'mix': (blip_mix, .8), 'tap': (tap, .5), 'slam': (slam, .95),
       'whistle': (whistle, .8), 'intro': (lambda: chord([392, 523.25, 659.25]), .8), 'final': (lambda: chord([523.25, 659.25, 783.99, 1046.5], 2.2), .9)}
for e in ev['audio']:
    fn, g = SND[e['type']]; add(e['t'], fn(), g)
buf = buf[:int(SR * total)]
peak = np.max(np.abs(buf)); buf = buf / peak * 0.82 if peak > 0 else buf
pcm = (buf * 32767).astype('<i2'); st = np.stack([pcm, pcm], axis=1)
with wave.open(sys.argv[2], 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
print('audio', sys.argv[2], round(total, 2), 's, events', len(ev['audio']))
