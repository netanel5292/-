#!/usr/bin/env python3
"""Snap the shot list to the beat grid of a song.
usage: beats.py <audio> <cuts.json> [--start S] [--bars-per-shot auto]
Writes cuts.json = list of cut times (len(SHOTS)+1), cut 0 = 0.0, relative to --start in the song.
"""
import sys, json, argparse
import numpy as np, librosa
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from shots import SHOTS  # noqa

ap = argparse.ArgumentParser()
ap.add_argument('audio'); ap.add_argument('out')
ap.add_argument('--start', type=float, default=0.0, help='song time where the film starts')
ap.add_argument('--end', type=float, default=None, help='song time where the film must end (default: song end)')
ap.add_argument('--scale', type=float, default=None, help='stretch designed durations (default: fit the song)')
a = ap.parse_args()

y, sr = librosa.load(a.audio, sr=22050, mono=True)
dur = len(y) / sr
tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units='time', tightness=100)
tempo = float(np.atleast_1d(tempo)[0])
onset = librosa.onset.onset_strength(y=y, sr=sr)
rms = librosa.feature.rms(y=y, frame_length=4096, hop_length=2048)[0]
print(f'song {dur:.1f}s tempo {tempo:.1f} bpm, {len(beats)} beats, beat period {np.median(np.diff(beats)):.3f}s')
# coarse loudness profile, 10 s buckets
t_r = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=2048)
prof = [float(rms[(t_r >= s) & (t_r < s + 10)].mean()) for s in np.arange(0, dur, 10)]
mx = max(prof)
print('energy per 10s:', ' '.join(f'{p / mx:.2f}' for p in prof))

end = a.end or dur
want = np.array([s['d'] for s in SHOTS], float)
avail = end - a.start
scale = a.scale or (avail / want.sum())
scale = float(np.clip(scale, 0.75, 1.6))
target = np.cumsum(want * scale) + a.start
grid = beats[(beats >= a.start - 0.05)]
cuts = [a.start]
for i, t in enumerate(target):
    lo = cuts[-1] + max(1.0, 0.55 * want[i] * scale)       # never shorter than ~half the plan
    cand = grid[grid >= lo]
    if len(cand) == 0:
        cuts.append(min(t, end)); continue
    k = np.argmin(np.abs(cand - t))
    cuts.append(float(cand[k]))
cuts = [c - a.start for c in cuts]
json.dump(cuts, open(a.out, 'w'))
d = np.diff(cuts)
print(f'scale {scale:.2f}; film {cuts[-1]:.1f}s of {avail:.1f}s available; shot length min {d.min():.2f} med {np.median(d):.2f} max {d.max():.2f}')
