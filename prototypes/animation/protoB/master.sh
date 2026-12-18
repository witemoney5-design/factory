#!/bin/bash
# Final mux for Prototype B: narration + a quiet procedural rain bed (pink noise, band-limited, slow gusts),
# loudness-normalised to -14 LUFS integrated, -1.5 dBTP (two-pass ffmpeg loudnorm). CPU only, no lock.
# usage: master.sh <video-from-remotion.mp4> <narration.wav> <out.mp4>
set -euo pipefail
V=$1; A=$2; OUT=$3; D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$A")
MIX="[1:a]aformat=sample_rates=48000:channel_layouts=mono[v];anoisesrc=color=pink:amplitude=0.5:sample_rate=48000:duration=$D,highpass=f=500,lowpass=f=7000,volume=0.05,tremolo=f=0.25:d=0.3[r];[v][r]amix=inputs=2:duration=first:normalize=0"
J=$(ffmpeg -hide_banner -nostats -i "$V" -i "$A" -filter_complex "$MIX,loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$J" | python3 -c "import json,sys;print(json.load(sys.stdin)['$1'])"; }
ffmpeg -v error -y -i "$V" -i "$A" -filter_complex "$MIX,loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true,aresample=48000[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -ac 2 -movflags +faststart "$OUT"
# loudnorm can land short of the target (measured -14.8 LUFS on v1): one static gain step to -14
I=$(ffmpeg -hide_banner -nostats -i "$OUT" -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1 | awk '{print $2}')
G=$(python3 -c "print(round(-14 - $I, 2))")
if python3 -c "import sys; sys.exit(0 if abs($G) > 0.2 else 1)"; then
  ffmpeg -v error -y -i "$OUT" -map 0 -c:v copy -af "volume=${G}dB,alimiter=limit=0.84" -c:a aac -b:a 192k -movflags +faststart "$OUT.tmp.mp4" && mv "$OUT.tmp.mp4" "$OUT"
fi
ffmpeg -hide_banner -nostats -i "$OUT" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|Peak):" | tail -2
