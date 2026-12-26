#!/usr/bin/env bash
# Optional reproducible offline render. Blender CPU, ffmpeg NLM (no proprietary models).
set -euo pipefail
cd "$(dirname "$0")"
raw="$(mktemp -d)"
trap 'rm -rf "$raw"' EXIT
blender -b --factory-startup -t 3 -P render_catalog.py -- "$raw"
for product in collection mira vesper terra; do
  ffmpeg -y -v error -threads 2 -i "$raw/$product.png" \
    -vf 'nlmeans=s=5:p=7:r=15:pc=5:rc=11' -c:v libwebp -quality 86 -compression_level 5 \
    "assets/$product.webp"
done
