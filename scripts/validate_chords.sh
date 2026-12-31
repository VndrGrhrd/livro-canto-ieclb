#!/usr/bin/env bash
set -euo pipefail

CHORDS_DIR="$(cd "$(dirname "$0")/.." && pwd)/public/chords"
shopt -s nullglob
files=("$CHORDS_DIR"/*.cho)

if [[ ${#files[@]} -eq 0 ]]; then
  echo "No .cho files found in $CHORDS_DIR"
  exit 0
fi

ok=0
fail=0
for f in "${files[@]}"; do
  if err=$(chordpro --generate=Text --output=/dev/null "$f" 2>&1); then
    ((ok+=1))
  else
    ((fail+=1))
    echo "FAIL: $(basename "$f"): $err"
  fi
done

echo "ChordPro validation: $ok OK, $fail failed (total ${#files[@]})"
exit $(( fail > 0 ? 1 : 0 ))
