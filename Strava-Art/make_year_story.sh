#!/usr/bin/env bash
# 15 s "year in runs" Instagram Story with a transparent background.
# Outputs in out/year/:
#   frames/                      450 transparent PNGs (1080x1920, 30 fps)
#   year_story_png_frames.zip    the same frames zipped, for import into an editor
#   year_story_transparent.webm  VP9 with alpha (layer it over a GIF/video)
#   year_story_preview.mp4       preview on black, plays anywhere
set -euo pipefail
cd "$(dirname "$0")"
python3 year_story.py
node year_story.js
O=out/year
rm -f "$O/year_story_png_frames.zip"
(cd "$O" && zip -qr year_story_png_frames.zip frames)
ffmpeg -y -loglevel error -framerate 30 -i "$O/frames/f%04d.png" \
  -c:v libvpx-vp9 -pix_fmt yuva420p -b:v 4M -auto-alt-ref 0 "$O/year_story_transparent.webm"
ffmpeg -y -loglevel error -framerate 30 -i "$O/frames/f%04d.png" \
  -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=44100 \
  -filter_complex "color=c=black:s=1080x1920:r=30[bg];[bg][0]overlay=shortest=1,format=yuv420p[v]" \
  -map "[v]" -map 1:a -shortest -c:v libx264 -profile:v high -preset slow -b:v 8M -maxrate 10M -bufsize 16M \
  -c:a aac -b:a 128k -movflags +faststart "$O/year_story_preview.mp4"
ls -lh "$O"/*.zip "$O"/*.webm "$O"/*.mp4
