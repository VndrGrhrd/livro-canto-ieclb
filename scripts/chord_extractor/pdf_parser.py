"""PDF XML parser using `pdftohtml -xml` with font-aware music/chord/lyric classification."""

from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Strict musical chord token regex (standard, altered, slash, optional parenthesized)
CHORD_CORE_RE = re.compile(
    r"^\(?[A-G](?:#|b)?(?:m|maj|min|dim|aug|sus|add|M|°|º)?[0-9]?"
    r"(?:M|maj|sus[24]?|add[0-9]+|dim|aug|°|º)?"
    r"(?:\([#b0-9,+mM]+\))?"
    r"(?:/[A-G](?:#|b)?)?\)?$"
)

# Continuation tokens that attach to a preceding chord root
CHORD_SUFFIX_RE = re.compile(
    r"^(?:[#b](?:m|maj|min|dim|aug|sus|add|°|º)?[0-9]?(?:/[A-G][#b]?)?|"
    r"m|M|m7|m6|m9|maj7|maj|min|dim|aug|sus|sus4|sus2|add9|°|º|7M|7\+|7|4|6|9|11|13|2|5|"
    r"/[A-G](?:#|b)?|\([#b0-9,+]+\)|\))$"
)

SECTION_LABEL_RE = re.compile(
    r"^(?:Refrão|Estribilho|Coro|Canto|Introdução|Coda|Final|Fim|Solo|Todos|Antífona)\s*:?$",
    re.IGNORECASE,
)

MUSIC_GLYPH_RE = re.compile(r"[¬«ˆ˙œ»=‰Œ“”&?%]|^l+$|^_+$|^fi$")
SINGLE_LETTER_WORDS = {"A", "E", "O"}


@dataclass
class TextItem:
    text: str
    top: float
    left: float
    width: float
    height: float
    font_family: str
    font_size: int
    is_italic: bool = False
    is_bold: bool = False

    @property
    def right(self) -> float:
        return self.left + self.width

    @property
    def bottom(self) -> float:
        return self.top + self.height

    @property
    def x_center(self) -> float:
        return self.left + self.width / 2.0


@dataclass
class ChordToken:
    text: str
    left: float
    right: float
    top: float
    bottom: float

    @property
    def x_center(self) -> float:
        return (self.left + self.right) / 2.0


@dataclass
class LyricBand:
    y_avg: float
    tokens: list[TextItem]
    is_italic: bool = False


@dataclass
class SectionLabel:
    text: str
    y: float
    left: float


@dataclass
class SystemBlock:
    """One musical system (chords above staff + stacked lyric lines below staff)."""

    staff_top: float
    chords: list[ChordToken] = field(default_factory=list)
    lyric_bands: list[LyricBand] = field(default_factory=list)
    labels: list[SectionLabel] = field(default_factory=list)


@dataclass
class ParsedPage:
    page_num: int
    width: float
    height: float
    systems: list[SystemBlock] = field(default_factory=list)
    standalone_labels: list[SectionLabel] = field(default_factory=list)
    bottom_lines: list[str] = field(default_factory=list)
    arrangement: str | None = None


TT_SUBSET_RE = re.compile(r"TT[0-9A-F]{4}t00")


def _is_music_font(family: str, size: int = 21) -> bool:
    if "Musi" in family or "Sonata" in family:
        return True
    if TT_SUBSET_RE.search(family) and size >= 16:
        return True
    return False


def _is_measure_num_font(family: str, size: int) -> bool:
    return bool(TT_SUBSET_RE.search(family)) and size <= 13


def run_pdftohtml_xml(
    pdf_path: Path,
    first_page: int | None = None,
    last_page: int | None = None,
) -> dict[int, tuple[ET.Element, dict[str, tuple[str, int]]]]:
    """Run `pdftohtml -xml` and return {page_number: (<page> Element, accumulated_fontspecs)}.

    Note: pdftohtml declares <fontspec> globally on the first page a font appears,
    so later pages reference font IDs defined on earlier pages.
    """
    cmd = ["pdftohtml", "-xml", "-stdout"]
    if first_page is not None:
        cmd.extend(["-f", str(first_page)])
    if last_page is not None:
        cmd.extend(["-l", str(last_page)])
    cmd.append(str(pdf_path))
    xml_bytes = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
    # Strip illegal XML control characters if any
    xml_str = xml_bytes.decode("utf-8", errors="replace")
    xml_str = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", xml_str)
    root = ET.fromstring(xml_str)
    global_fontspecs: dict[str, tuple[str, int]] = {}
    pages: dict[int, tuple[ET.Element, dict[str, tuple[str, int]]]] = {}
    for page_el in root.findall("page"):
        for fs in page_el.findall("fontspec"):
            fid = fs.attrib["id"]
            fam = fs.attrib.get("family", "").split("+")[-1]
            sz = int(float(fs.attrib.get("size", "0")))
            global_fontspecs[fid] = (fam, sz)
        pnum = int(page_el.attrib["number"])
        pages[pnum] = (page_el, dict(global_fontspecs))
    return pages


def _extract_page_items(
    page_el: ET.Element,
    fontspecs: dict[str, tuple[str, int]] | None = None,
) -> tuple[list[TextItem], list[float], str | None]:
    """Extract typed TextItems, staff Y-coordinates, and arrangement credit from a <page>."""
    if fontspecs is None:
        fontspecs = {}
        for fs in page_el.findall("fontspec"):
            fid = fs.attrib["id"]
            fam = fs.attrib.get("family", "").split("+")[-1]
            sz = int(float(fs.attrib.get("size", "0")))
            fontspecs[fid] = (fam, sz)

    items: list[TextItem] = []
    staff_ys: list[float] = []
    arrangement: str | None = None

    for t in page_el.findall("text"):
        fid = t.attrib.get("font", "")
        fam, sz = fontspecs.get(fid, ("", 0))
        raw_txt = "".join(t.itertext()).strip()
        if not raw_txt or re.fullmatch(r"[()\s]+", raw_txt):
            continue

        top = float(t.attrib["top"])
        left = float(t.attrib["left"])
        width = float(t.attrib["width"])
        height = float(t.attrib["height"])
        is_italic = t.find("i") is not None
        is_bold = t.find("b") is not None

        # Detect staff lines (music font size >= 24 containing '===')
        if _is_music_font(fam, sz) and sz >= 24:
            if "===" in raw_txt and width > 200:
                staff_ys.append(top)
            continue

        # Discard measure numbers (TTxxxxt00 size <= 13)
        if _is_measure_num_font(fam, sz):
            continue

        # Discard Times page numbers (digits near top/bottom margin) and volta brackets (size >= 17)
        # Keep Times 10-14 because some hymns (e.g. LCI 17, 280, 496) set chord symbols in Times!
        if fam == "Times":
            if sz >= 17 or (raw_txt.isdigit() and (top < 150 or top > 1140)):
                continue

        # Extract arrangement credit from header (Helvetica 12 ONLY — never Helvetica 10 chord extensions!)
        if fam == "Helvetica" and sz == 12 and top < 220 and left > 200:
            m = re.search(r"\bA:\s*([A-Za-zÀ-ÿ0-9 .,'()-]+)", raw_txt)
            if m and not arrangement:
                arrangement = m.group(1).strip().rstrip(".,;")
            continue

        # Discard title (Helvetica >= 20)
        if fam == "Helvetica" and sz >= 20:
            continue

        # Keep chord accidentals from music font (size 16..23, '#' or 'b')
        if _is_music_font(fam, sz):
            if raw_txt in {"#", "b"} and left > 120:
                items.append(
                    TextItem(
                        text=raw_txt,
                        top=top,
                        left=left,
                        width=width,
                        height=height,
                        font_family=fam,
                        font_size=sz,
                    )
                )
            continue

        # Discard header credits (Helvetica 12 near top)
        if fam == "Helvetica" and sz == 12 and top < 210:
            continue

        items.append(
            TextItem(
                text=raw_txt,
                top=top,
                left=left,
                width=width,
                height=height,
                font_family=fam,
                font_size=sz,
                is_italic=is_italic,
                is_bold=is_bold,
            )
        )

    # Deduplicate staff Y-positions (multiple '=' segments on same staff line)
    staff_ys.sort()
    dedup_staves: list[float] = []
    for y in staff_ys:
        if not dedup_staves or abs(y - dedup_staves[-1]) > 15.0:
            dedup_staves.append(y)

    return items, dedup_staves, arrangement


def _group_staves_into_systems(staff_ys: list[float]) -> list[tuple[float, float]]:
    """Group individual staves into musical systems [(top_staff_y, bottom_staff_y), ...].

    In this 3-voice hymnal, staves within a system are ~100-140px apart,
    while consecutive systems are ~200-400px apart (or separated by lyrics).
    Wait: actually soprano-alto gap is ~115-160px (with lyrics between them!)
    and alto-bass gap is ~110-130px. Let's detect systems using chord/lyric positions
    or gap clustering.
    """
    if not staff_ys:
        return []
    # Return raw staff Ys; system grouping is refined using actual chord bands
    return [(y, y) for y in staff_ys]


def _merge_chord_tokens(raw_tokens: list[TextItem]) -> list[ChordToken]:
    """Merge split chord pieces: root ('F') + accidental ('#') + quality ('m') + ext ('7') + slash ('/A')."""
    if not raw_tokens:
        return []

    # Sort left-to-right
    toks = sorted(raw_tokens, key=lambda t: (t.left, t.top))
    merged: list[ChordToken] = []
    i = 0
    while i < len(toks):
        cur = toks[i]
        cur_txt = cur.text
        cur_left = cur.left
        cur_right = cur.right
        cur_top = cur.top
        cur_bottom = cur.bottom

        while i + 1 < len(toks):
            nxt = toks[i + 1]
            gap = nxt.left - cur_right
            # Allow slight overlap (-4px) up to 11px gap for superscripts/accidentals
            if -4.0 <= gap <= 11.0:
                cand = cur_txt + nxt.text
                is_acc = _is_music_font(nxt.font_family) and nxt.text in {"#", "b"}
                is_ext = nxt.font_size <= 11 and re.fullmatch(r"[0-9M#b()+/]+", nxt.text) is not None
                is_open_paren = cur_txt == "("
                is_slash_pending = cur_txt.endswith("/")
                if (
                    is_open_paren
                    or is_slash_pending
                    or (is_acc and re.search(r"[A-G]$", cur_txt))
                    or (is_ext and CHORD_CORE_RE.match(cand))
                    or (CHORD_SUFFIX_RE.match(nxt.text) and CHORD_CORE_RE.match(cand))
                ):
                    cur_txt = cand
                    cur_right = max(cur_right, nxt.right)
                    cur_top = min(cur_top, nxt.top)
                    cur_bottom = max(cur_bottom, nxt.bottom)
                    i += 1
                    continue
            break

        if CHORD_CORE_RE.match(cur_txt):
            merged.append(
                ChordToken(
                    text=cur_txt,
                    left=cur_left,
                    right=cur_right,
                    top=cur_top,
                    bottom=cur_bottom,
                )
            )
        i += 1

    return merged


def _is_chord_band(band: list[TextItem], merged: list[ChordToken]) -> bool:
    """Decide whether a horizontal band of tokens is a chord line (not lyrics)."""
    if not merged:
        return False
    # Count non-music-font tokens in band
    non_acc = [t for t in band if not _is_music_font(t.font_family)]
    if not non_acc:
        return False
    # Strong font signal: chords are Helvetica size 13/14 + extensions size 10
    chord_font_ratio = sum(1 for t in non_acc if t.font_size <= 14) / len(non_acc)
    if chord_font_ratio < 0.7:
        return False

    # Check how many non-accidental tokens were consumed into valid chords
    # Reject lines that contain normal multi-letter Portuguese words (e.g. LCI 641 verse 1 in size 13!)
    non_chord_words = [
        t for t in non_acc
        if not CHORD_CORE_RE.match(t.text)
        and not CHORD_SUFFIX_RE.match(t.text)
        and t.text not in {"(", ")"}
        and not t.text.isdigit()
    ]
    if non_chord_words:
        # Allow at most 1 stray token if there are >= 3 chords, otherwise it's lyrics
        if len(non_chord_words) > 1 or len(merged) < 3:
            return False

    # Guard against single-letter Portuguese words ('A', 'E', 'O') masquerading as a chord band
    non_ambig = [c for c in merged if c.text not in SINGLE_LETTER_WORDS]
    if not non_ambig and len(merged) > 2:
        return False

    return True


def _normalize_chord_text(text: str) -> str:
    """Normalize PDF chord quirks to clean ChordPro/ChordSheetJS symbols."""
    txt = text.strip()
    # Keep parentheses only if balanced, otherwise strip stray parens
    if txt.startswith("(") and not txt.endswith(")"):
        txt = txt[1:]
    if txt.endswith(")") and not txt.startswith("("):
        txt = txt[:-1]
    txt = txt.replace("°", "dim").replace("º", "dim")
    return txt


def parse_page(
    page_el: ET.Element,
    page_num: int,
    is_first_page: bool = True,
    fontspecs: dict[str, tuple[str, int]] | None = None,
) -> ParsedPage:
    """Parse a single PDF page <page> XML element into structured systems, labels, and bottom stanzas."""
    width = float(page_el.attrib.get("width", "892"))
    height = float(page_el.attrib.get("height", "1263"))
    items, staff_ys, arrangement = _extract_page_items(page_el, fontspecs=fontspecs)

    parsed = ParsedPage(
        page_num=page_num,
        width=width,
        height=height,
        arrangement=arrangement,
    )

    if not items:
        return parsed

    min_y = 70.0 if is_first_page else 50.0
    accidentals = [t for t in items if _is_music_font(t.font_family) and t.top >= min_y - 30.0]
    text_items = [t for t in items if not _is_music_font(t.font_family) and t.top >= min_y]

    # Group text_items into tight horizontal bands by bottom baseline (within 7px)
    text_items.sort(key=lambda t: (t.top, t.left))
    bands: list[list[TextItem]] = []
    for it in text_items:
        if not bands or abs(it.top - bands[-1][0].top) > 7.5:
            bands.append([it])
        else:
            bands[-1].append(it)

    classified: list[tuple[str, float, Any]] = []
    for band in bands:
        band.sort(key=lambda t: t.left)
        y_avg = sum(t.top for t in band) / len(band)
        bottom_avg = sum(t.bottom for t in band) / len(band)
        full_txt = " ".join(t.text for t in band).strip()

        # 1. Section labels (Helvetica 16 or standalone label like 'Refrão', 'Estribilho:', 'Fim')
        if SECTION_LABEL_RE.match(full_txt):
            lbl = full_txt.rstrip(":")
            if lbl.lower() not in {"fim", "canto", "introdução"}:
                classified.append(("label", y_avg, SectionLabel(text=lbl, y=y_avg, left=band[0].left)))
            continue

        # 2. Check if this band is a chord band (attaching nearby music-font accidentals by baseline!)
        band_with_acc = list(band)
        for acc in accidentals:
            # Music-font '#'/'b' aligns with chord baseline (bottom within ±12px, or top within -28..+8px)
            if abs(acc.bottom - bottom_avg) <= 14.0 or (y_avg - 28.0 <= acc.top <= y_avg + 8.0):
                if any(
                    -4.0 <= (acc.left - t.right) <= 10.0 and re.search(r"[A-G]$", t.text)
                    for t in band
                ):
                    band_with_acc.append(acc)

        merged_chords = _merge_chord_tokens(band_with_acc)
        if _is_chord_band(band, merged_chords):
            for c in merged_chords:
                c.text = _normalize_chord_text(c.text)
            classified.append(("chord", y_avg, merged_chords))
            continue

        # 3. Otherwise it's a lyric band (filter out stray music glyphs)
        lyric_toks = [t for t in band if not MUSIC_GLYPH_RE.search(t.text)]
        if lyric_toks:
            # Check if band starts with inline label like "Estribilho:" + lyrics
            if len(lyric_toks) > 1 and SECTION_LABEL_RE.match(lyric_toks[0].text):
                lbl_tok = lyric_toks.pop(0)
                classified.append(
                    ("label", y_avg, SectionLabel(text=lbl_tok.text.rstrip(":"), y=y_avg, left=lbl_tok.left))
                )
            text_check = " ".join(t.text for t in lyric_toks)
            if re.search(r"[A-Za-zÀ-ÿ]", text_check):
                italic_ratio = sum(1 for t in lyric_toks if t.is_italic) / len(lyric_toks)
                classified.append(
                    ("lyric", y_avg, LyricBand(y_avg=y_avg, tokens=lyric_toks, is_italic=italic_ratio >= 0.6))
                )

    # Pair each chord band with the lyric bands belonging to its musical system
    used_indices: set[int] = set()
    pending_labels: list[SectionLabel] = []

    for idx, (kind, y_val, payload) in enumerate(classified):
        if kind == "label":
            if idx not in used_indices:
                pending_labels.append(payload)
                used_indices.add(idx)
            continue
        if kind != "chord":
            continue

        used_indices.add(idx)
        sys_block = SystemBlock(
            staff_top=y_val,
            chords=payload,
            labels=list(pending_labels),
        )
        pending_labels.clear()

        # Collect lyric bands directly below this chord band (before next chord band)
        prev_y = y_val
        for j in range(idx + 1, len(classified)):
            l_kind, l_y, l_payload = classified[j]
            if l_kind == "chord":
                break
            if l_kind == "label":
                if l_y - y_val <= 120.0:
                    sys_block.labels.append(l_payload)
                    used_indices.add(j)
                continue
            if l_kind == "lyric":
                # First lyric band under chords is typically 50-115px below chord band;
                # subsequent stacked stanza bands are 15-26px apart.
                max_gap = 125.0 if not sys_block.lyric_bands else 32.0
                if (l_y - prev_y) <= max_gap and (l_y - y_val) <= 260.0:
                    sys_block.lyric_bands.append(l_payload)
                    used_indices.add(j)
                    prev_y = l_y
                else:
                    break

        parsed.systems.append(sys_block)

    # Any remaining unused labels
    parsed.standalone_labels.extend(pending_labels)

    # Remaining unused lyric bands are bottom-of-page extra stanzas (possibly multi-column!)
    # We still record them for reference/debugging; canonical text comes from lci-hinos.json.
    for idx, (kind, _y, payload) in enumerate(classified):
        if kind == "lyric" and idx not in used_indices:
            txt = " ".join(t.text for t in payload.tokens).strip()
            if txt:
                parsed.bottom_lines.append(txt)

    return parsed
