"""Normalize Brazilian chord notation for ChordPro CLI & ChordSheetJS compatibility.

Default normalizations:
- 7M / 7+ -> maj7
- ° / º   -> dim
- X4      -> Xsus4 (e.g., G4 -> Gsus4, D4 -> Dsus4)
- Removes outer parentheses around chords like (G7) -> G7

Usage:
    python3 scripts/normalize_chords.py "C7M Dm7 G4 C°"
    python3 scripts/normalize_chords.py --file musica.cho
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CHORD_TOKEN_RE = re.compile(
    r"^\(?[A-G](?:#|b)?(?:m|maj|min|dim|aug|sus|add|M|°|º)?[0-9]?"
    r"(?:M|maj|sus[24]?|add[0-9]+|dim|aug|°|º|\+)?"
    r"(?:\([#b0-9,+mM]+\))?"
    r"(?:/[A-G](?:#|b)?)?\)?$"
)


def is_chord_token(token: str) -> bool:
    """Return True if token matches standard musical chord grammar."""
    return bool(CHORD_TOKEN_RE.match(token.strip()))


def sanitize_chord_for_chordpro(chord: str) -> str:
    """Normalize a single chord symbol for ChordPro CLI / ChordSheetJS."""
    c = chord.strip()
    if c.startswith("(") and c.endswith(")"):
        c = c[1:-1].strip()
    c = c.replace("°", "dim").replace("º", "dim")
    c = re.sub(r"7M$", "maj7", c)
    c = re.sub(r"7\+$", "maj7", c)
    c = re.sub(r"^([A-G](?:#|b)?)4$", r"\1sus4", c)
    return c


def sanitize_line_chords(line: str) -> str:
    """Normalize every [Chord] tag inside a ChordPro line."""
    return re.sub(
        r"\[([^\]]+)\]",
        lambda m: f"[{sanitize_chord_for_chordpro(m.group(1))}]",
        line,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Normalize Brazilian chord notation for ChordPro compatibility."
    )
    parser.add_argument("chords", nargs="*", help="Chord tokens to normalize")
    parser.add_argument("--file", type=Path, help="ChordPro (.cho) file to inspect/normalize")
    parser.add_argument("--in-place", action="store_true", help="Write changes back to --file")
    args = parser.parse_args()

    if args.file:
        text = args.file.read_text(encoding="utf-8")
        out_lines = [sanitize_line_chords(ln) for ln in text.splitlines(keepends=True)]
        result = "".join(out_lines)
        if args.in_place:
            args.file.write_text(result, encoding="utf-8")
        else:
            sys.stdout.write(result)
        return 0

    raw = " ".join(args.chords)
    tokens = raw.split()
    if not tokens:
        parser.print_help()
        return 1

    print(" ".join(sanitize_chord_for_chordpro(t) for t in tokens))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
