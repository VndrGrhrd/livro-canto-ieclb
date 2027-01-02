#!/usr/bin/env bash
set -euo pipefail

# Validate one .cho file or all .cho files in a directory using the `chordpro` CLI.
# Usage:
#   bash scripts/validate_chords.sh path/to/song.cho
#   bash scripts/validate_chords.sh path/to/chords-dir

if [[ $# -lt 1 ]]; then
  echo "Usage: bash scripts/validate_chords.sh <file.cho | directory>" >&2
  exit 2
fi

if ! command -v chordpro >/dev/null 2>&1; then
  echo "ERROR: 'chordpro' CLI not found in PATH." >&2
  exit 127
fi

target="$1"
files=()

if [[ -f "$target" ]]; then
  files=("$target")
elif [[ -d "$target" ]]; then
  shopt -s nullglob
  files=("$target"/*.cho)
else
  echo "ERROR: Path not found: $target" >&2
  exit 2
fi

if [[ ${#files[@]} -eq 0 ]]; then
  echo "No .cho files found at $target"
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
