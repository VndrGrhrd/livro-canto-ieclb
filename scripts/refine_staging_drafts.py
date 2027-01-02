#!/usr/bin/env python3
"""Refine CEG staging .cho files using the upgraded chord_extractor.stanza_projector.

For each CEG .cho that has both:
- a chorded stanza 1 (from OpusChords score extraction), and
- a `{comment: Letra completa (referência)}` block with numbered stanzas (1., 2., 3., ...),

this script:
1. Extracts the ordered chord sequence and syllable-slot template from the chorded score lines.
2. Parses the clean reference lyrics into `CanonicalSection` stanzas (verses + chorus).
3. Maps stanza 1 chords cleanly onto reference stanza 1 (via proportional/syllable alignment)
   and projects onto stanzas 2, 3, 4... using the upgraded `project_missing_stanzas()`.
4. Records `{meta: stanzas_projected ...}` and writes updated `.cho` files + a comparison report.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
SCRIPTS_DIR = ROOT / "livro-canto-ieclb/scripts"
SKILL_SCRIPTS = ROOT / "livro-canto-ieclb/.agents/skills/chordpro-ocr-skill/scripts"
sys.path.insert(0, str(SKILL_SCRIPTS))

from chord_extractor.lyrics_reconciler import CanonicalSection, insert_chords_into_line  # type: ignore
from chord_extractor.stanza_projector import _syllabify_clean_mapped, project_missing_stanzas  # type: ignore

STAGING_CEG = SCRIPTS_DIR / "output_staging/ceg"
REPORTS_DIR = SCRIPTS_DIR / "output_staging/reports"

CHORD_TAG_RE = re.compile(r"\[([^\]]+)\]")
REF_MARKER = "{comment: Letra completa (referência)}"


def extract_chord_positions_from_line(line: str) -> tuple[str, list[tuple[int, str]]]:
    """Strip [Chord] tags from a line and return (plain_text, [(char_idx, chord), ...])."""
    plain = []
    placements = []
    pos = 0
    cursor = 0
    for m in CHORD_TAG_RE.finditer(line):
        chunk = line[cursor:m.start()]
        plain.append(chunk)
        pos += len(chunk)
        placements.append((pos, m.group(1)))
        cursor = m.end()
    tail = line[cursor:]
    plain.append(tail)
    return "".join(plain), placements


def parse_reference_stanzas(ref_lines: list[str], title: str) -> list[CanonicalSection]:
    """Parse numbered stanzas and optional (Estribilho)/(Refrão) from CEG reference block."""
    sections: list[CanonicalSection] = []
    cur_kind = "verse"
    cur_num = 0
    cur_lines: list[str] = []

    def flush():
        nonlocal cur_lines
        if cur_lines:
            sections.append(CanonicalSection(
                kind=cur_kind,
                stanza_num=cur_num,
                label=f"{cur_num}." if cur_kind == "verse" and cur_num else ("Refrão" if cur_kind == "chorus" else ""),
                lines=cur_lines,
                chords_per_line=[[] for _ in cur_lines],
                chorded_lines=list(cur_lines),
                source="none",
                similarity=0.0,
            ))
            cur_lines = []

    for ln in ref_lines:
        s = ln.strip()
        if not s:
            flush()
            continue
        # Remove trailing LCI/HPD/CS ref on title/first line
        s = re.sub(r"\s+(?:LCI|HPD(?:\s+I+)?|CS\s+I+)\s+\d+\s*$", "", s).strip()
        if not s or s.upper() == title.upper() or re.fullmatch(r"\d+", s):
            continue
        # Skip short ALL-CAPS theme/title headings (e.g., "ENCONTRO", "LOUVOR")
        if s.isupper() and len(s.split()) <= 4 and not re.match(r"^\d+\.", s):
            continue
        if re.match(r"^\(?(estribilho|refr[aã]o|coro|estr\.?)\)?$", s, re.I):
            flush()
            cur_kind = "chorus"
            cur_num = 0
            continue
        m_num = re.match(r"^(\d+)\.\s*(.+)$", s)
        if m_num:
            flush()
            cur_kind = "verse"
            cur_num = int(m_num.group(1))
            cur_lines.append(s)
            continue
        cur_lines.append(s)

    flush()
    return sections


def process_ceg_file(cho_path: Path) -> dict | None:
    text = cho_path.read_text(encoding="utf-8")
    if REF_MARKER not in text:
        return None
    parts = text.split("\n\n", 1)
    if len(parts) != 2:
        return None
    header_block, body_block = parts
    if REF_MARKER not in body_block:
        return None

    chorded_raw, ref_raw = body_block.split(REF_MARKER, 1)
    chorded_lines = [ln.strip() for ln in chorded_raw.splitlines() if ln.strip()]
    ref_lines = [ln.strip() for ln in ref_raw.splitlines() if ln.strip()]
    if not chorded_lines or not ref_lines:
        return None

    m_title = re.search(r"^\{title:\s*(.*?)\}$", header_block, re.M)
    title = m_title.group(1).strip() if m_title else cho_path.stem

    # Flatten chorded score lines into syllable-level chord stream
    src_plain_all = []
    src_placements_all: list[tuple[int, str]] = []
    for cl in chorded_lines:
        pl, chs = extract_chord_positions_from_line(cl)
        if pl.strip():
            offset = len(" ".join(src_plain_all)) + (1 if src_plain_all else 0)
            src_plain_all.append(pl.strip())
            for ci, ch in chs:
                src_placements_all.append((offset + min(ci, len(pl.strip())), ch))
    if not src_placements_all:
        return None

    sections = parse_reference_stanzas(ref_lines, title)
    if len(sections) < 2:
        return None

    # Use stanza 1 explicitly as PDF template
    v1 = next((s for s in sections if s.kind == "verse" and s.stanza_num == 1), next((s for s in sections if s.kind == "verse"), sections[0]))
    if len(" ".join(v1.lines)) < 25:
        return None
    v1_spans = []
    for li, ln in enumerate(v1.lines):
        sp, _ = _syllabify_clean_mapped(ln)
        for _syl, orig_s, _orig_e in sp:
            v1_spans.append((li, orig_s))
    if not v1_spans:
        return None

    src_full = " ".join(src_plain_all)
    src_spans, _ = _syllabify_clean_mapped(src_full)
    if not src_spans:
        return None

    # Map each score chord to relative syllable index inside stanza 1
    v1_chords: list[list[tuple[int, str]]] = [[] for _ in v1.lines]
    src_n = len(src_spans)
    v1_n = len(v1_spans)
    prev_t = -1
    for char_pos, ch in src_placements_all:
        src_si = min(range(src_n), key=lambda k: abs(src_spans[k][1] - char_pos))
        ratio = src_si / max(1, src_n - 1)
        t_si = int(round(ratio * (v1_n - 1)))
        if t_si <= prev_t and prev_t + 1 < v1_n:
            t_si = prev_t + 1
        t_si = max(0, min(v1_n - 1, t_si))
        prev_t = t_si
        li, orig_s = v1_spans[t_si]
        v1_chords[li].append((orig_s, ch))

    v1.chords_per_line = v1_chords
    v1.chorded_lines = [insert_chords_into_line(ln, v1_chords[i]) for i, ln in enumerate(v1.lines)]
    v1.source = "pdf"
    v1.similarity = 0.90

    # Project onto remaining stanzas using the upgraded stanza_projector!
    proj_idxs = project_missing_stanzas(sections)
    if not proj_idxs:
        return None

    # Rebuild body keeping all projected stanzas
    new_body_blocks = []
    proj_nums = []
    avg_proj_sim = []
    for idx, sec in enumerate(sections):
        if sec.kind == "chorus":
            new_body_blocks.append("{comment: Refrão}\n" + "\n".join(sec.chorded_lines))
        else:
            new_body_blocks.append("\n".join(sec.chorded_lines))
        if idx in proj_idxs:
            proj_nums.append(str(sec.stanza_num or (idx + 1)))
            avg_proj_sim.append(sec.similarity)

    mean_sim = round(sum(avg_proj_sim) / len(avg_proj_sim), 3) if avg_proj_sim else 0.90
    # Update header metas
    header_lines = [ln for ln in header_block.splitlines() if not ln.startswith("{meta: stanzas_projected") and not ln.startswith("{meta: projection_confidence")]
    header_lines.append(f"{{meta: stanzas_projected {','.join(proj_nums)}}}")
    header_lines.append(f"{{meta: projection_confidence {mean_sim:.3f}}}")

    out_text = "\n".join(header_lines) + "\n\n" + "\n\n".join(new_body_blocks) + "\n"
    cho_path.write_text(out_text, encoding="utf-8")
    return {
        "file": cho_path.name,
        "title": title,
        "stanzas_total": len(sections),
        "stanzas_projected": proj_nums,
        "projection_confidence": mean_sim,
    }


def main():
    results = []
    for cho in sorted(STAGING_CEG.glob("*.cho")):
        r = process_ceg_file(cho)
        if r:
            results.append(r)

    report_path = REPORTS_DIR / "ceg_projection_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({
            "total_projected_files": len(results),
            "high_proj_conf_ge_90": sum(1 for r in results if r["projection_confidence"] >= 0.90),
            "items": results,
        }, f, ensure_ascii=False, indent=2)
    print(f"Projected {len(results)} CEG files ({sum(1 for r in results if r['projection_confidence'] >= 0.90)} with proj_conf >= 0.90)")
    print("Report:", report_path)


if __name__ == "__main__":
    main()
