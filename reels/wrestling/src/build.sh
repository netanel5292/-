#!/bin/bash
# Rebuilds the wrestling reel. Usage: REEL_RAW=/path/to/source/clips ./build.sh [out.mp4]
# Needs ffmpeg, python3 (numpy, Pillow not required), node + playwright (Chromium).
set -e
cd "$(dirname "$0")"
OUT="${1:-../jewjitsu-wrestling-reel.mp4}"
W="${REEL_WORK:-./_work}"; mkdir -p "$W/shots" "$W/ov"
export REEL_RAW="${REEL_RAW:-./raw}"
REEL_SHOTS="$W/shots/" python3 shots.py                      # 1. cut, crop and retime every shot
rm -f "$W"/ov/*.png                                           # 2. animated captions as transparent PNG frames
for r in "0 168" "168 336" "336 504" "504 672"; do node render_overlay.js "$W/ov" $r & done; wait
python3 synth.py "$W/track.wav"                               # 3. original music (synthesized, no samples)
python3 - > "$W/concat.txt" <<'PY'
from spec import SHOTS
for s in SHOTS: print("file 'shots/%s.mp4'" % s[0])
PY
ffmpeg -v error -y -f concat -safe 0 -i "$W/concat.txt" -framerate 30 -i "$W/ov/f%04d.png" -i "$W/track.wav" \
 -filter_complex "[0:v]eq=contrast=1.10:saturation=1.22:gamma=0.97,colorbalance=rs=-0.02:bs=0.03:rh=0.03:bh=-0.03,unsharp=5:5:0.55:5:5:0.0,vignette=angle=PI/7,gblur=sigma=5:enable='gte(t,17.6)'[v0];[1:v]format=rgba[ov];[v0][ov]overlay=0:0:format=auto,fade=t=out:st=22.15:d=0.25,format=yuv420p[v];[2:a]loudnorm=I=-14:TP=-1.5:LRA=9,afade=t=out:st=21.9:d=0.5,atrim=0:22.4[a]" \
 -map "[v]" -map "[a]" -r 30 -t 22.4 -c:v libx264 -preset slow -crf 17 -profile:v high -level 4.2 -maxrate 14M -bufsize 28M \
 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a aac -b:a 256k -ar 44100 -movflags +faststart "$OUT"
echo "built $OUT"
