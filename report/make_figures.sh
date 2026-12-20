#!/bin/sh
# 把 linux/tctl 的 SVG 插图转成 PDF，供 LaTeX 使用。需要 Google Chrome。
# 用法：sh report/make_figures.sh
set -e
cd "$(dirname "$0")"
chrome="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
tmp=$(mktemp -d)
for svg in ../linux/tctl/*.svg; do
  name=$(basename "$svg" .svg)
  w=$(sed -n 's/.* width="\([0-9]*\)" height="\([0-9]*\)".*/\1/p' "$svg" | head -1)
  h=$(sed -n 's/.* width="\([0-9]*\)" height="\([0-9]*\)".*/\2/p' "$svg" | head -1)
  { printf '<!DOCTYPE html><meta charset="utf-8"><style>@page{size:%spx %spx;margin:0}body{margin:0}svg{display:block}</style>' "$w" "$h"
    cat "$svg"; } > "$tmp/$name.html"
  "$chrome" --headless --disable-gpu --user-data-dir="$tmp/profile" --no-pdf-header-footer \
    --print-to-pdf="figures/$name.pdf" "file://$tmp/$name.html" 2>/dev/null
done
rm -rf "$tmp"
ls figures
