"""Reconcile PDF chord-syllable anchors onto canonical lyrics from lci-hinos.json."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from .pdf_aligner import ChordAnchor, PdfSection
from .pt_syllabify import snap_to_syllable_start, strip_accents

CHORUS_HEADER_RE = re.compile(r"^(?:Refrão|Estribilho|Coro|Antífona)\s*:?\s*(.*)$", re.IGNORECASE)
STANZA_NUM_RE = re.compile(r"^(\d{1,2})\.\s*(.*)$")


@dataclass
class CanonicalSection:
    kind: str  # "verse" | "chorus"
    stanza_num: int | None
    label: str | None
    lines: list[str]
    chorded_lines: list[str] = field(default_factory=list)
    chords_per_line: list[list[tuple[int, str]]] = field(default_factory=list)  # [(char_idx, chord), ...]
    source: str = "none"  # "pdf" | "projected" | "chorus_copy" | "none"
    similarity: float = 0.0


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Return (normalized_alnum_lowercase, list_of_original_char_indices)."""
    norm_chars: list[str] = []
    index_map: list[int] = []
    for idx, ch in enumerate(text):
        base = strip_accents(ch).lower()
        for bch in base:
            if bch.isalnum():
                norm_chars.append(bch)
                index_map.append(idx)
    return "".join(norm_chars), index_map


def parse_canonical_lyrics(raw_lyrics: str) -> list[CanonicalSection]:
    """Parse canonical lyrics from lci-hinos.json into structured CanonicalSections."""
    if not raw_lyrics or not raw_lyrics.strip():
        return []

    raw_blocks = re.split(r"\n\s*\n+", raw_lyrics.strip())
    sections: list[CanonicalSection] = []

    for blk in raw_blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if not lines:
            continue

        kind = "verse"
        label: str | None = None
        stanza_num: int | None = None

        m_ch = CHORUS_HEADER_RE.match(lines[0])
        if m_ch:
            kind = "chorus"
            label = "Refrão"
            rest = m_ch.group(1).strip()
            if rest:
                lines[0] = rest
            else:
                lines = lines[1:]
                if not lines:
                    # Standalone "Refrão" marker referencing an earlier chorus
                    sections.append(
                        CanonicalSection(kind="chorus", stanza_num=None, label="Refrão", lines=[])
                    )
                    continue
        else:
            m_st = STANZA_NUM_RE.match(lines[0])
            if m_st:
                stanza_num = int(m_st.group(1))

        sections.append(
            CanonicalSection(
                kind=kind,
                stanza_num=stanza_num,
                label=label,
                lines=lines,
            )
        )

    return sections


def _strip_leading_stanza_num(text: str) -> str:
    return re.sub(r"^\d{1,2}\.\s*", "", text).strip()


def _text_similarity(a: str, b: str) -> float:
    na, _ = normalize_with_map(_strip_leading_stanza_num(a))
    nb, _ = normalize_with_map(_strip_leading_stanza_num(b))
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb, autojunk=False).ratio()


def insert_chords_into_line(line: str, placements: list[tuple[int, str]]) -> str:
    """Insert [Chord] markers at character indices in `line` (preserving order)."""
    if not placements:
        return line
    # Sort by position, keeping original chord order for ties
    indexed = [(pos, order, chord) for order, (pos, chord) in enumerate(placements)]
    indexed.sort(key=lambda x: (x[0], x[1]))

    out: list[str] = []
    prev = 0
    for pos, _order, chord in indexed:
        clamped = max(prev, min(pos, len(line)))
        out.append(line[prev:clamped])
        out.append(f"[{chord}]")
        prev = clamped
    out.append(line[prev:])
    return "".join(out)


def map_pdf_section_to_canonical(pdf_sec: PdfSection, canon_sec: CanonicalSection) -> float:
    """Map chord anchors from `pdf_sec` onto `canon_sec.lines` via normalized character alignment.

    Populates `canon_sec.chords_per_line`, `canon_sec.chorded_lines`, `canon_sec.source`, and `canon_sec.similarity`.
    """
    if not canon_sec.lines or not pdf_sec.anchors:
        return 0.0

    # Join canonical lines with '\n' while keeping line start/end offsets
    joined_canon = "\n".join(canon_sec.lines)
    line_spans: list[tuple[int, int]] = []
    cur = 0
    for ln in canon_sec.lines:
        line_spans.append((cur, cur + len(ln)))
        cur += len(ln) + 1

    # Strip stanza number prefix from canonical line 0 ONLY for alignment (keep offset shift!)
    prefix_skip = 0
    m_st = STANZA_NUM_RE.match(canon_sec.lines[0])
    if m_st:
        prefix_skip = len(canon_sec.lines[0]) - len(m_st.group(2))

    pdf_norm, pdf_map = normalize_with_map(pdf_sec.flat_text)
    canon_norm, canon_map_raw = normalize_with_map(joined_canon[prefix_skip:])
    canon_map = [idx + prefix_skip for idx in canon_map_raw]

    if not pdf_norm or not canon_norm:
        return 0.0

    sm = difflib.SequenceMatcher(None, pdf_norm, canon_norm, autojunk=False)
    similarity = sm.ratio()
    blocks = sm.get_matching_blocks()  # list of Match(a, b, size)

    def pdf_orig_to_norm(orig_pos: int) -> int:
        # Find first norm index whose orig position >= orig_pos
        for ni, oi in enumerate(pdf_map):
            if oi >= orig_pos:
                return ni
        return len(pdf_map) - 1

    def pdf_norm_to_canon_norm(p_idx: int) -> int:
        # Locate in matching blocks or interpolate between surrounding blocks
        prev_a, prev_b = 0, 0
        for blk in blocks:
            if blk.size == 0:
                break
            if blk.a <= p_idx < blk.a + blk.size:
                return blk.b + (p_idx - blk.a)
            if p_idx < blk.a:
                # Interpolate in the gap [prev_a, blk.a) -> [prev_b, blk.b)
                span_a = max(1, blk.a - prev_a)
                span_b = max(0, blk.b - prev_b)
                ratio = (p_idx - prev_a) / span_a
                return min(len(canon_norm) - 1, prev_b + int(round(ratio * span_b)))
            prev_a = blk.a + blk.size
            prev_b = blk.b + blk.size
        # Past the last matching block
        span_a = max(1, len(pdf_norm) - prev_a)
        span_b = max(0, len(canon_norm) - prev_b)
        ratio = (p_idx - prev_a) / span_a
        return min(len(canon_norm) - 1, prev_b + int(round(ratio * span_b)))

    placements_per_line: list[list[tuple[int, str]]] = [[] for _ in canon_sec.lines]

    for anchor in pdf_sec.anchors:
        p_norm_i = pdf_orig_to_norm(anchor.char_offset)
        c_norm_i = max(0, min(pdf_norm_to_canon_norm(p_norm_i), len(canon_map) - 1))
        joined_char_pos = canon_map[c_norm_i]

        # Locate which canonical line contains joined_char_pos
        target_line_idx = len(canon_sec.lines) - 1
        char_in_line = 0
        for l_idx, (ls, le) in enumerate(line_spans):
            if ls <= joined_char_pos <= le:
                target_line_idx = l_idx
                char_in_line = joined_char_pos - ls
                break

        snapped_pos = snap_to_syllable_start(canon_sec.lines[target_line_idx], char_in_line)
        placements_per_line[target_line_idx].append((snapped_pos, anchor.chord))

    canon_sec.chords_per_line = placements_per_line
    canon_sec.chorded_lines = [
        insert_chords_into_line(ln, placements_per_line[idx])
        for idx, ln in enumerate(canon_sec.lines)
    ]
    canon_sec.source = "pdf"
    canon_sec.similarity = similarity
    return similarity


def reconcile_sections(
    pdf_sections: list[PdfSection],
    canon_sections: list[CanonicalSection],
) -> list[CanonicalSection]:
    """Match and reconcile PDF sections onto canonical sections from lci-hinos.json."""
    if not canon_sections:
        return []

    usable_pdf = [ps for ps in pdf_sections if ps.flat_text.strip() and ps.anchors]
    if not usable_pdf:
        return canon_sections

    # Case 1: Only 1 canonical section (single-block hymn) -> combine all PDF sections in order
    if len(canon_sections) == 1:
        parts: list[str] = []
        merged_anchors: list[ChordAnchor] = []
        merged_chords: list[str] = []
        for ps in usable_pdf:
            offset = len(" ".join(parts)) + (1 if parts else 0)
            for a in ps.anchors:
                merged_anchors.append(ChordAnchor(char_offset=offset + a.char_offset, chord=a.chord))
            parts.append(ps.flat_text)
            merged_chords.extend(ps.chords_raw)
        combined = PdfSection(
            kind=canon_sections[0].kind,
            stanza_num=canon_sections[0].stanza_num,
            label=canon_sections[0].label,
            flat_text=" ".join(parts),
            anchors=merged_anchors,
            chords_raw=merged_chords,
        )
        map_pdf_section_to_canonical(combined, canon_sections[0])
        return canon_sections

    # Case 1b: Through-composed PDF (1 unnumbered PDF section spanning multiple canonical paragraphs, e.g. LCI 155)
    non_empty_canon = [cs for cs in canon_sections if cs.lines]
    if len(usable_pdf) == 1 and usable_pdf[0].stanza_num is None and len(non_empty_canon) > 1:
        ps = usable_pdf[0]
        all_lines = [ln for cs in non_empty_canon for ln in cs.lines]
        sim_all = _text_similarity(ps.flat_text, " ".join(all_lines))
        best_single_sim = max(_text_similarity(ps.flat_text, " ".join(cs.lines)) for cs in non_empty_canon)
        if sim_all > best_single_sim + 0.08 and sim_all >= 0.55:
            merged_cs = CanonicalSection(
                kind="verse",
                stanza_num=None,
                label=None,
                lines=all_lines,
            )
            map_pdf_section_to_canonical(ps, merged_cs)
            cursor = 0
            for cs in non_empty_canon:
                n = len(cs.lines)
                cs.chords_per_line = merged_cs.chords_per_line[cursor : cursor + n]
                cs.chorded_lines = merged_cs.chorded_lines[cursor : cursor + n]
                cs.source = "pdf"
                cs.similarity = sim_all
                cursor += n
            return canon_sections

    # Case 2: Multiple canonical sections -> match each PDF section to its best canonical section
    used_canon: set[int] = set()
    used_pdf: set[int] = set()

    # Pass A: Exact stanza number + high text similarity
    for p_idx, ps in enumerate(usable_pdf):
        if ps.stanza_num is None:
            continue
        best_c: int | None = None
        best_sim = 0.0
        for c_idx, cs in enumerate(canon_sections):
            if c_idx in used_canon or not cs.lines:
                continue
            if cs.stanza_num == ps.stanza_num:
                sim = _text_similarity(ps.flat_text, " ".join(cs.lines))
                if sim > best_sim:
                    best_sim = sim
                    best_c = c_idx
        if best_c is not None and best_sim >= 0.45:
            map_pdf_section_to_canonical(ps, canon_sections[best_c])
            used_canon.add(best_c)
            used_pdf.add(p_idx)

    # Pass B: Best global text similarity for remaining PDF sections (choruses, unnumbered verses)
    candidates: list[tuple[float, int, int]] = []
    for p_idx, ps in enumerate(usable_pdf):
        if p_idx in used_pdf:
            continue
        for c_idx, cs in enumerate(canon_sections):
            if c_idx in used_canon or not cs.lines:
                continue
            sim = _text_similarity(ps.flat_text, " ".join(cs.lines))
            # Bonus if chorus matches chorus
            if ps.kind == "chorus" and cs.kind == "chorus":
                sim += 0.1
            candidates.append((sim, p_idx, c_idx))

    candidates.sort(reverse=True)
    for sim, p_idx, c_idx in candidates:
        if p_idx in used_pdf or c_idx in used_canon:
            continue
        if sim < 0.42:
            break
        ps = usable_pdf[p_idx]
        cs = canon_sections[c_idx]
        # Inherit chorus classification from PDF if canonical didn't label it explicitly
        if ps.kind == "chorus" and cs.stanza_num is None:
            cs.kind = "chorus"
            cs.label = cs.label or ps.label or "Refrão"
        map_pdf_section_to_canonical(ps, cs)
        used_pdf.add(p_idx)
        used_canon.add(c_idx)

    # Pass C: If canonical split one PDF section across 2+ consecutive blocks (or vice versa),
    # handle leftover PDF sections by matching against concatenated remaining canonical sections.
    remaining_pdf = [usable_pdf[i] for i in range(len(usable_pdf)) if i not in used_pdf]
    remaining_canon_idx = [i for i in range(len(canon_sections)) if i not in used_canon and canon_sections[i].lines]

    if remaining_pdf and remaining_canon_idx:
        # Try matching each remaining PDF section against individual or pairs of remaining canonical sections
        for ps in remaining_pdf:
            for idx_pos in range(len(remaining_canon_idx) - 1):
                c1 = remaining_canon_idx[idx_pos]
                c2 = remaining_canon_idx[idx_pos + 1]
                if c1 in used_canon or c2 in used_canon:
                    continue
                pair_lines = canon_sections[c1].lines + canon_sections[c2].lines
                sim = _text_similarity(ps.flat_text, " ".join(pair_lines))
                if sim >= 0.55:
                    merged_cs = CanonicalSection(
                        kind=canon_sections[c1].kind,
                        stanza_num=canon_sections[c1].stanza_num,
                        label=canon_sections[c1].label,
                        lines=pair_lines,
                    )
                    map_pdf_section_to_canonical(ps, merged_cs)
                    n1 = len(canon_sections[c1].lines)
                    canon_sections[c1].chords_per_line = merged_cs.chords_per_line[:n1]
                    canon_sections[c1].chorded_lines = merged_cs.chorded_lines[:n1]
                    canon_sections[c1].source = "pdf"
                    canon_sections[c1].similarity = sim
                    canon_sections[c2].chords_per_line = merged_cs.chords_per_line[n1:]
                    canon_sections[c2].chorded_lines = merged_cs.chorded_lines[n1:]
                    canon_sections[c2].source = "pdf"
                    canon_sections[c2].similarity = sim
                    used_canon.add(c1)
                    used_canon.add(c2)
                    break

    return canon_sections
