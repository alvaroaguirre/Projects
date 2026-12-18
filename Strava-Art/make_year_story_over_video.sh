#!/usr/bin/env bash
# Composite the transparent year story frames over a phone video -> Instagram Story MP4.
# The video is scaled/cropped to 1080x1920, time-stretched to the animation's 15 s and
# slightly darkened so the orange routes and white text read over bright footage.
# Usage: ./make_year_story_over_video.sh path/to/video.mp4 [out.mp4]
set -euo pipefail
cd "$(dirname "$0")"
IN="$1"; OUT="${2:-out/year/year_story_ig.mp4}"
DUR=15
SRC=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
F=$(python3 -c "print($DUR/$SRC)")   # video slow-down factor
AT=$(python3 -c "print($SRC/$DUR)")  # matching audio tempo
VF="[0:v]setpts=$F*PTS,fps=30,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,\
eq=brightness=-0.06:contrast=1.04:saturation=1.08,colorchannelmixer=rr=0.82:gg=0.82:bb=0.82[bg];\
[bg][1:v]overlay=format=auto,format=yuv420p[v]"
if ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$IN" | grep -q .; then
  AIN=(); AMAP=(-map 0:a:0 -af "atempo=$AT,afade=t=out:st=$((DUR - 1)):d=1")
else
  AIN=(-f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100); AMAP=(-map 2:a)
fi
ffmpeg -y -loglevel error -i "$IN" -framerate 30 -i out/year/frames/f%04d.png "${AIN[@]}" \
  -filter_complex "$VF" -map "[v]" "${AMAP[@]}" -t $DUR \
  -c:v libx264 -profile:v high -preset slow -b:v 10M -maxrate 12M -bufsize 20M -r 30 -g 60 \
  -c:a aac -b:a 160k -movflags +faststart "$OUT"
ls -lh "$OUT"
