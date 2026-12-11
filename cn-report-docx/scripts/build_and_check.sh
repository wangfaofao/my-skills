#!/usr/bin/env bash
# Build a .docx, render it to PDF and per-page PNGs for visual inspection.
# Usage: bash build_and_check.sh path/to/out.docx [outdir]
set -euo pipefail
DOCX="$1"
OUT="${2:-preview}"
BASE="$(basename "${DOCX%.*}")"
rm -rf "$OUT"; mkdir -p "$OUT"
soffice --headless --convert-to pdf "$DOCX" --outdir "$OUT" >/dev/null 2>&1
PDF="$OUT/$BASE.pdf"
[ -f "$PDF" ] || { echo "PDF conversion failed"; exit 1; }
pdftoppm -png -r 70 "$PDF" "$OUT/p"
echo "PDF:  $PDF"
echo "PNGs: $OUT/p-*.png  ($(ls "$OUT"/p-*.png | wc -l) pages)"
echo "Now review EVERY page image, then fix layout and re-run."
