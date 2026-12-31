"""Align PDF chord tokens to lyric syllables and assemble continuous PDF sections."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .pdf_parser import ChordToken, LyricBand, ParsedPage, SystemBlock, TextItem

CHORUS_LABELS = {"refrão", "estribilho", "coro", "antífona"}


@dataclass
class ChordAnchor:
    char_offset: int
    chord: str


@dataclass
class PdfSection:
    kind: str  # "verse" | "chorus" | "instrumental"
    stanza_num: int | None
    label: str | None
    flat_text: str
    anchors: list[ChordAnchor] = field(default_factory=list)
    chords_raw: list[str] = field(default_factory=list)


def _horizontal_distance(chord: ChordToken, tok: TextItem) -> float:
    """Distance from chord center to token horizontal box (0 if inside box)."""
    cx = chord.x_center
    if tok.left <= cx <= tok.right:
        return 0.0
    if cx < tok.left:
        return tok.left - cx
    return cx - tok.right


def _strip_stanza_prefix(tokens: list[TextItem]) -> tuple[int | None, list[TextItem]]:
    """Extract leading stanza number ('1.', '2.', or glued '1.Quan') from lyric tokens."""
    if not tokens:
        return None, []
    work = list(tokens)
    first = work[0]
    m_exact = re.fullmatch(r"(\d{1,2})\.", first.text)
    if m_exact:
        work.pop(0)
        return int(m_exact.group(1)), work
    m_glued = re.match(r"^(\d{1,2})\.\s*(.+)$", first.text)
    if m_glued:
        num = int(m_glued.group(1))
        # Create a shallow copy without the stanza number prefix
        rest_tok = TextItem(
            text=m_glued.group(2),
            top=first.top,
            left=first.left + 14.0,
            width=max(4.0, first.width - 14.0),
            height=first.height,
            font_family=first.font_family,
            font_size=first.font_size,
            is_italic=first.is_italic,
            is_bold=first.is_bold,
        )
        work[0] = rest_tok
        return num, work
    return None, work


def _align_band(chords: list[ChordToken], band: LyricBand) -> tuple[int | None, str, list[ChordAnchor]]:
    """Align chords onto one LyricBand, returning (stanza_num, joined_text, chord_anchors)."""
    stanza_num, tokens = _strip_stanza_prefix(band.tokens)
    if not tokens:
        return stanza_num, "", []

    # Identify word/syllable tokens (exclude standalone hyphen separators '-' from chord targets)
    target_indices = [
        idx for idx, tok in enumerate(tokens)
        if tok.text.strip() not in {"-", "—", "–", "_"}
    ]
    if not target_indices:
        return stanza_num, "", []

    assigned: dict[int, list[str]] = {}
    for chord in chords:
        best_idx = min(
            target_indices,
            key=lambda idx: (_horizontal_distance(chord, tokens[idx]), abs(tokens[idx].left - chord.left)),
        )
        assigned.setdefault(best_idx, []).append(chord.text)

    # Reconstruct text while tracking exact character offsets for each chord anchor
    out_chars: list[str] = []
    anchors: list[ChordAnchor] = []
    pending_join = False

    for idx, tok in enumerate(tokens):
        raw = tok.text.strip()
        if raw == "-":
            pending_join = True
            continue

        # Handle internal split tokens like "- la" or "a -"
        leading_hyphen = raw.startswith("-")
        trailing_hyphen = raw.endswith("-")
        clean = raw.strip("-").strip()
        if not clean:
            if leading_hyphen or trailing_hyphen:
                pending_join = True
            continue

        # Add space unless joining syllables with a hyphen
        if out_chars and not (pending_join or leading_hyphen):
            out_chars.append(" ")

        start_pos = len("".join(out_chars))
        for ch_str in assigned.get(idx, []):
            anchors.append(ChordAnchor(char_offset=start_pos, chord=ch_str))

        out_chars.append(clean)
        pending_join = trailing_hyphen

    return stanza_num, "".join(out_chars), anchors


def _detect_section_kind(system: SystemBlock, band: LyricBand) -> tuple[str, str | None]:
    for lbl in system.labels:
        if lbl.text.lower() in CHORUS_LABELS:
            return "chorus", lbl.text
    if band.is_italic:
        return "chorus", "Refrão"
    return "verse", None


def align_pages_to_sections(pages: list[ParsedPage]) -> tuple[list[PdfSection], list[str]]:
    """Align all systems across a hymn's pages into continuous PdfSections and return all chords."""
    all_chords: list[str] = []
    # Intermediate blocks:
    # ('single', kind, label, stanza_num, text, anchors, chords_list)
    # ('multi', kind, label, [(stanza_num, text, anchors), ...], chords_list)
    raw_blocks: list[tuple] = []

    current_label: str | None = None
    current_kind: str = "verse"

    for page in pages:
        for sys_block in page.systems:
            sys_chords = [c.text for c in sys_block.chords]
            all_chords.extend(sys_chords)

            # Check section labels attached to this system
            for lbl in sys_block.labels:
                if lbl.text.lower() in CHORUS_LABELS:
                    current_kind = "chorus"
                    current_label = lbl.text
                else:
                    current_label = lbl.text

            if not sys_block.lyric_bands:
                if sys_chords:
                    raw_blocks.append(("instrumental", "instrumental", current_label, None, "", [], sys_chords))
                continue

            if len(sys_block.lyric_bands) == 1:
                band = sys_block.lyric_bands[0]
                b_kind, b_lbl = _detect_section_kind(sys_block, band)
                # Keep chorus state if previous system started a chorus and this band is italic or has no stanza number
                snum, txt, anch = _align_band(sys_block.chords, band)
                if snum is not None:
                    b_kind = "verse"
                    b_lbl = None
                    current_kind = "verse"
                    current_label = None
                elif b_kind == "chorus":
                    current_kind = "chorus"
                    current_label = b_lbl or current_label or "Refrão"
                else:
                    b_kind = current_kind
                    b_lbl = current_label
                raw_blocks.append(("single", b_kind, b_lbl, snum, txt, anch, sys_chords))
            else:
                # Multiple stacked lyric bands (stanzas 1..k under one system)
                current_kind = "verse"
                current_label = None
                aligned_rows = [_align_band(sys_block.chords, b) for b in sys_block.lyric_bands]
                raw_blocks.append(("multi", "verse", None, aligned_rows, sys_chords))

    # Merge consecutive blocks into continuous PdfSections
    sections: list[PdfSection] = []
    i = 0
    while i < len(raw_blocks):
        blk = raw_blocks[i]
        btype = blk[0]

        if btype == "instrumental":
            sections.append(
                PdfSection(
                    kind="instrumental",
                    stanza_num=None,
                    label=blk[2],
                    flat_text="",
                    anchors=[],
                    chords_raw=list(blk[6]),
                )
            )
            i += 1
        elif btype == "multi":
            k = len(blk[3])
            group = [blk]
            while i + 1 < len(raw_blocks) and raw_blocks[i + 1][0] == "multi" and len(raw_blocks[i + 1][3]) == k:
                i += 1
                group.append(raw_blocks[i])
            for row_idx in range(k):
                stanza_num: int | None = None
                parts: list[str] = []
                merged_anchors: list[ChordAnchor] = []
                merged_chords: list[str] = []
                for g in group:
                    snum, txt, anch = g[3][row_idx]
                    if stanza_num is None and snum is not None:
                        stanza_num = snum
                    offset = len(" ".join(parts)) + (1 if parts else 0)
                    for a in anch:
                        merged_anchors.append(ChordAnchor(char_offset=offset + a.char_offset, chord=a.chord))
                    if txt:
                        parts.append(txt)
                    merged_chords.extend(g[4])
                sections.append(
                    PdfSection(
                        kind="verse",
                        stanza_num=stanza_num,
                        label=None,
                        flat_text=" ".join(parts),
                        anchors=merged_anchors,
                        chords_raw=merged_chords,
                    )
                )
            i += 1
        elif btype == "single":
            _, kind, label, snum, txt, anch, schords = blk
            parts = [txt] if txt else []
            merged_anchors = list(anch)
            merged_chords = list(schords)
            while i + 1 < len(raw_blocks) and raw_blocks[i + 1][0] == "single":
                nxt = raw_blocks[i + 1]
                _, n_kind, n_label, n_snum, n_txt, n_anch, n_chords = nxt
                # Start a new section if stanza number changes or kind switches (chorus <-> verse)
                if n_snum is not None or n_kind != kind:
                    break
                offset = len(" ".join(parts)) + (1 if parts else 0)
                for a in n_anch:
                    merged_anchors.append(ChordAnchor(char_offset=offset + a.char_offset, chord=a.chord))
                if n_txt:
                    parts.append(n_txt)
                merged_chords.extend(n_chords)
                i += 1
            sections.append(
                PdfSection(
                    kind=kind,
                    stanza_num=snum,
                    label=label,
                    flat_text=" ".join(parts),
                    anchors=merged_anchors,
                    chords_raw=merged_chords,
                )
            )
            i += 1

    return sections, all_chords


def detect_key(all_chords: list[str]) -> str | None:
    """Detect the hymn's primary key from its final cadence chord."""
    if not all_chords:
        return None
    last = all_chords[-1].strip("()")
    if "/" in last:
        last = last.split("/", 1)[0]
    m = re.match(r"^([A-G](?:#|b)?m?)", last)
    return m.group(1) if m else last
