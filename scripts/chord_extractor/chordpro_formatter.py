"""Format reconciled CanonicalSections into valid ChordPro (.cho) documents."""

from __future__ import annotations

import re

from .lyrics_reconciler import CanonicalSection

# Normalize chord notation for full ChordPro CLI + ChordSheetJS compatibility
def sanitize_chord_for_chordpro(chord: str) -> str:
    c = chord.strip()
    if c.startswith("(") and c.endswith(")"):
        c = c[1:-1].strip()
    c = c.replace("°", "dim").replace("º", "dim")
    # Common Brazilian notation fixes: 7M -> maj7, 4 -> sus4 when standalone like D4/G4
    c = re.sub(r"7M$", "maj7", c)
    c = re.sub(r"7\+$", "maj7", c)
    # Keep standard chords intact; normalize bare X4 -> Xsus4 (e.g., G4 -> Gsus4, D4 -> Dsus4)
    c = re.sub(r"^([A-G](?:#|b)?)4$", r"\1sus4", c)
    return c


def sanitize_line_chords(line: str) -> str:
    return re.sub(r"\[([^\]]+)\]", lambda m: f"[{sanitize_chord_for_chordpro(m.group(1))}]", line)


def format_chordpro(
    lci_num: int,
    title: str,
    subtitle: str,
    key: str | None,
    sections: list[CanonicalSection],
    fallback_lyrics: str = "",
) -> str:
    """Render header + sections into a clean ChordPro document."""
    header: list[str] = [f"{{title: LCI {lci_num} — {title}}}"]
    if subtitle:
        header.append(f"{{subtitle: {subtitle}}}")
    if key:
        clean_key = sanitize_chord_for_chordpro(key)
        header.append(f"{{key: {clean_key}}}")
    header.append(f"{{meta: lci {lci_num}}}")
    header.append("{meta: status draft}")
    header.append("")

    if not sections:
        body = fallback_lyrics.strip() if fallback_lyrics else "{comment: Sem cifras detectadas na partitura}"
        return "\n".join(header) + body + "\n"

    has_chorus = any(s.kind == "chorus" for s in sections)
    body_lines: list[str] = []

    for idx, sec in enumerate(sections):
        if idx > 0 and body_lines and body_lines[-1] != "":
            body_lines.append("")

        # Standalone chorus repeat marker (e.g. "Refrão" with no lines)
        if sec.kind == "chorus" and not sec.lines:
            body_lines.append(f"{{comment: {sec.label or 'Refrão'}}}")
            continue

        lines_to_emit = sec.chorded_lines if sec.chorded_lines else sec.lines
        lines_to_emit = [sanitize_line_chords(ln) for ln in lines_to_emit]

        if sec.kind == "chorus":
            body_lines.append("{start_of_chorus}")
            body_lines.append(f"{{comment: {sec.label or 'Refrão'}}}")
            body_lines.extend(lines_to_emit)
            body_lines.append("{end_of_chorus}")
        else:
            if has_chorus and sec.stanza_num is None:
                body_lines.append("{comment: Verso}")
            body_lines.extend(lines_to_emit)

    return "\n".join(header) + "\n".join(body_lines).rstrip() + "\n"
