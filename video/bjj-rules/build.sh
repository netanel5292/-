#!/bin/sh
# Re-renders the explainer video. Needs: node with playwright, ffmpeg, python3 with numpy.
# Usage: sh video/bjj-rules/build.sh   (output: video/bjj-competition-rules.mp4)
set -e
cd "$(dirname "$0")"
TMP="${TMPDIR:-/tmp}/bjj-rules-build"; mkdir -p "$TMP"
export NODE_PATH="${NODE_PATH:-/opt/node-tools/node_modules}"
EVENTS_ONLY=1 node render.js "$TMP/out.mp4"          # writes audio-events.json (sound cue times)
python3 audio.py "$TMP/audio-events.json" "$TMP/sfx.wav"
node render.js "$TMP/out.mp4" "$TMP/sfx.wav"
cp "$TMP/out.mp4" ../bjj-competition-rules.mp4
echo "saved video/bjj-competition-rules.mp4"
