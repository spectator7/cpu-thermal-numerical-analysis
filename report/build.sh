#!/bin/sh
# 编译报告，生成 main.pdf。用法：sh report/build.sh
# 优先使用 latexmk（TeX Live），否则使用 tectonic。
cd "$(dirname "$0")" || exit 1
if command -v latexmk >/dev/null; then
  latexmk -xelatex -interaction=nonstopmode main.tex && latexmk -c
else
  t=$(command -v tectonic || echo "$HOME/miniforge3/envs/latex/bin/tectonic")
  "$t" -X compile main.tex
fi
