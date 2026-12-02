#!/usr/bin/env bash
# =============================================================================
#  build.sh — builds deepfield.theme.css from the source and the generator
#
#  1. generates the background picture (tools/generate-background.py)
#  2. embeds it as base64 in place of @BACKGROUND@ (src/deepfield.src.css)
#
#  Needs Python 3 with numpy and Pillow. On NixOS / with Nix:
#      nix-shell -p "python3.withPackages (p: [ p.numpy p.pillow ])" --run ./build.sh
# =============================================================================
set -euo pipefail                       # stop on any error or unset variable
cd "$(dirname "$0")"

python3 -I tools/generate-background.py assets/background.webp

# Small preview for the README (not used by the theme)
python3 -I -c "from PIL import Image; Image.open('assets/background.webp').resize((1600, 500)).save('assets/preview.webp', quality=85)"

# Embed the picture in place of @BACKGROUND@, streamed (the base64 text is
# too big to be passed as a command argument):
#   1. everything before the placeholder line
#   2. that line, with the data: URL (base64 -w0 = on one single line)
#   3. everything after it
src=src/deepfield.src.css
line=$(grep -m1 "@BACKGROUND@" "$src")
{
  sed "/@BACKGROUND@/,\$d" "$src"
  printf "%s" "${line%%@BACKGROUND@*}"
  printf "data:image/webp;base64,"
  base64 -w0 assets/background.webp
  printf "%s\n" "${line#*@BACKGROUND@}"
  sed "1,/@BACKGROUND@/d" "$src"
} > deepfield.theme.css

echo "deepfield.theme.css: $(du -h deepfield.theme.css | cut -f1)"
