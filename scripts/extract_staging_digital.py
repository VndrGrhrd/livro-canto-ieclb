#!/usr/bin/env python3
"""Extract digital chorded PDFs from webcrap2 (legado), webcrap3 (kilchb), and CEG into staging .cho files.

Follows the chordpro-ocr skill:
- Uses `pdftohtml -xml -stdout` with global <fontspec> map across all pages.
- Distinguishes Tipo A (letra cifrada) vs Tipo B (partitura com OpusChords/Anastasia/etc.).
- Rejoins hyphenated syllables from scores and snaps chords via pt_syllabify.snap_to_syllable_start.
- Normalizes chords with normalize_chords.sanitize_chord_for_chordpro.
- Writes JSON & CSV confidence reports (score > 0.90 approved, <= 0.90 draft for review).
"""
from __future__ import annotations

import csv
import difflib
import json
import os
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
SKILL_SCRIPTS = ROOT / "livro-canto-ieclb/.agents/skills/chordpro-ocr-skill/scripts"
sys.path.insert(0, str(SKILL_SCRIPTS))

from normalize_chords import is_chord_token, sanitize_chord_for_chordpro  # type: ignore
from pt_syllabify import snap_to_syllable_start  # type: ignore

OUT_DIR = ROOT / "livro-canto-ieclb/scripts/output_staging"
REPORTS_DIR = OUT_DIR / "reports"
for sub in ("legado", "wc3", "ceg", "congrenaje", "reports"):
    (OUT_DIR / sub).mkdir(parents=True, exist_ok=True)


# ---------- helpers ----------

def slugify(s: str, max_len: int = 50) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:max_len].strip("-") or "sem-titulo"


def norm_cmp(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def is_music_font(family: str) -> bool:
    fl = (family or "").lower()
    return any(k in fl for k in ("opus", "anastasia", "sonata", "musi", "petrucci", "bravura", "maestro", "engraver", "finale", "jazzcord")) and "chord" not in fl


def is_chord_font(family: str) -> bool:
    fl = (family or "").lower()
    return "opuschords" in fl or ("chord" in fl and "symbol" not in fl)


def clean_unicode_music(s: str) -> str:
    # OpusChords uses private-use chars sometimes for # and b
    return (
        s.replace("\uf062", "b")
        .replace("\uf023", "#")
        .replace("♭", "b")
        .replace("♯", "#")
        .replace("º", "dim")
        .replace("°", "dim")
        .replace("\xa0", " ")
    )


def strict_chord_check(tok: str) -> bool:
    t = clean_unicode_music(tok).strip()
    if not t or len(t) > 16:
        return False
    return is_chord_token(t)


def is_strong_chord(tok: str) -> bool:
    t = clean_unicode_music(tok).strip()
    if t.startswith("(") and t.endswith(")"):
        t = t[1:-1].strip()
    if not strict_chord_check(t):
        return False
    # Exclude bare single letters A, E (too common in PT/DE lyrics)
    return t not in ("A", "E", "O")


def is_pua_text(s: str) -> bool:
    if not s:
        return True
    non_space = [c for c in s if not c.isspace()]
    if not non_space:
        return True
    pua = sum(1 for c in non_space if 0xE000 <= ord(c) <= 0xF8FF)
    return (pua / len(non_space)) > 0.4


@dataclass
class TextNode:
    page: int
    top: int
    left: int
    width: int
    height: int
    font_id: str
    family: str
    size: int
    bold: bool
    italic: bool
    text: str


def parse_pdf_xml(pdf_path: Path, first_page: Optional[int] = None, last_page: Optional[int] = None) -> Tuple[List[TextNode], Dict[int, Tuple[int, int]]]:
    cmd = ["pdftohtml", "-xml", "-stdout", "-enc", "UTF-8"]
    if first_page is not None:
        cmd += ["-f", str(first_page)]
    if last_page is not None:
        cmd += ["-l", str(last_page)]
    cmd.append(str(pdf_path))
    try:
        raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, timeout=25)
    except Exception:
        return [], {}
    xml_str = raw.decode("utf-8", "ignore")
    # Strip invalid XML control chars
    xml_str = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", xml_str)
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError:
        return [], {}

    fontspecs: Dict[str, Tuple[str, int]] = {}
    nodes: List[TextNode] = []
    page_dims: Dict[int, Tuple[int, int]] = {}

    for page_el in root.findall("page"):
        pnum = int(page_el.attrib.get("number", "1"))
        pw = int(page_el.attrib.get("width", "900"))
        ph = int(page_el.attrib.get("height", "1200"))
        page_dims[pnum] = (pw, ph)
        for fs in page_el.findall("fontspec"):
            fid = fs.attrib["id"]
            fam = fs.attrib.get("family", "")
            sz = int(float(fs.attrib.get("size", "12")))
            fontspecs[fid] = (fam, sz)
        for t in page_el.findall("text"):
            txt = "".join(t.itertext())
            if not txt or not txt.strip():
                continue
            fid = t.attrib.get("font", "")
            fam, sz = fontspecs.get(fid, ("", 12))
            has_b = t.find(".//b") is not None or "bold" in fam.lower()
            has_i = t.find(".//i") is not None or "italic" in fam.lower()
            nodes.append(TextNode(
                page=pnum,
                top=int(float(t.attrib.get("top", "0"))),
                left=int(float(t.attrib.get("left", "0"))),
                width=int(float(t.attrib.get("width", "0"))),
                height=int(float(t.attrib.get("height", "12"))),
                font_id=fid,
                family=fam,
                size=sz,
                bold=has_b,
                italic=has_i,
                text=txt,
            ))
    return nodes, page_dims


def guess_key_from_chords(chords: List[str]) -> Optional[str]:
    if not chords:
        return None
    last = sanitize_chord_for_chordpro(chords[-1])
    m = re.match(r"^([A-G](?:#|b)?m?)", last)
    return m.group(1) if m else None


def join_score_syllables(tokens: List[TextNode]) -> Tuple[str, List[Tuple[int, int]]]:
    """Rejoin hyphenated syllables from a score lyric row.

    Returns (joined_line, token_spans) where token_spans[i] = (start_idx, end_idx) in joined_line.
    Preserves natural word spacing and removes score-only syllable hyphens ('Se - nhor' -> 'Senhor').
    """
    if not tokens:
        return "", []
    toks = sorted(tokens, key=lambda n: n.left)
    out = ""
    spans: List[Tuple[int, int]] = []
    prev_end_x: Optional[int] = None
    prev_was_hyphen = False

    for i, tok in enumerate(toks):
        t = tok.text.strip()
        if not t:
            spans.append((len(out), len(out)))
            continue
        # Score hyphen token standing alone
        if t in ("-", "–"):
            prev_was_hyphen = True
            spans.append((len(out), len(out)))
            prev_end_x = tok.left + tok.width
            continue
        # Underscore extender in Anastasia/Finale lyrics
        if re.fullmatch(r"_+", t):
            spans.append((len(out), len(out)))
            prev_end_x = tok.left + tok.width
            continue
        # Replace lyric elision underscore 'Se_u' -> 'Se u'
        t_clean = re.sub(r"_+", " ", t).strip()
        ends_hyphen = t_clean.endswith("-") and len(t_clean) > 1
        starts_hyphen = t_clean.startswith("-") and len(t_clean) > 1
        if starts_hyphen:
            t_clean = t_clean[1:]
            prev_was_hyphen = True
        if ends_hyphen:
            t_clean = t_clean[:-1]

        # Decide whether to insert a space before this token
        need_space = False
        if out:
            if prev_was_hyphen:
                need_space = False
            elif prev_end_x is not None:
                gap = tok.left - prev_end_x
                # Typical syllable gap within word vs new word
                if gap >= 5:
                    need_space = True
            else:
                need_space = True
        if need_space:
            out += " "
        start_idx = len(out)
        out += t_clean
        end_idx = len(out)
        spans.append((start_idx, end_idx))
        prev_end_x = tok.left + tok.width
        prev_was_hyphen = ends_hyphen

    return out, spans


def insert_chords_at_positions(lyric: str, placements: List[Tuple[int, str]]) -> str:
    """Insert [Chord] tags into lyric after snapping each char index to syllable start."""
    if not placements:
        return lyric
    if not lyric:
        return " ".join(f"[{sanitize_chord_for_chordpro(c)}]" for _, c in placements)
    snapped: List[Tuple[int, str]] = []
    for idx, ch in placements:
        c_norm = sanitize_chord_for_chordpro(ch)
        if not c_norm:
            continue
        pos = max(0, min(len(lyric), idx))
        if pos < len(lyric):
            try:
                pos = snap_to_syllable_start(lyric, pos)
            except Exception:
                pass
            pos = max(0, min(len(lyric), pos))
        snapped.append((pos, c_norm))
    snapped.sort(key=lambda x: x[0])

    # Build from left to right
    res = []
    cursor = 0
    for pos, c_norm in snapped:
        if pos > cursor:
            res.append(lyric[cursor:pos])
            cursor = pos
        res.append(f"[{c_norm}]")
    res.append(lyric[cursor:])
    return "".join(res)


def group_rows(nodes: List[TextNode], y_tol: int = 6) -> List[List[TextNode]]:
    if not nodes:
        return []
    ordered = sorted(nodes, key=lambda n: (n.top, n.left))
    rows: List[List[TextNode]] = []
    cur: List[TextNode] = [ordered[0]]
    cur_y = ordered[0].top
    for n in ordered[1:]:
        if abs(n.top - cur_y) <= y_tol:
            cur.append(n)
            cur_y = int(sum(x.top for x in cur) / len(cur))
        else:
            rows.append(sorted(cur, key=lambda x: x.left))
            cur = [n]
            cur_y = n.top
    rows.append(sorted(cur, key=lambda x: x.left))
    return rows


def extract_chords_from_row(row: List[TextNode]) -> List[Tuple[int, str]]:
    """Extract (x_left, chord_symbol) pairs from a chord row (handles multi-chord single <text> nodes)."""
    items: List[Tuple[int, str]] = []
    for n in row:
        raw = clean_unicode_music(n.text)
        if not raw.strip():
            continue
        n_len = max(1, len(raw))
        # Find individual whitespace-delimited tokens with offsets
        for m in re.finditer(r"\S+", raw):
            tok = m.group(0)
            if strict_chord_check(tok):
                x = n.left + int((m.start() / n_len) * max(1, n.width))
                items.append((x, tok))
    items.sort(key=lambda t: t[0])
    return items


def is_chord_only_row(row: List[TextNode]) -> bool:
    tokens = []
    for n in row:
        for tok in clean_unicode_music(n.text).split():
            if tok.strip() in ("//:", "://", "|", "||", "x2", "(2x)", "2x"):
                continue
            tokens.append(tok.strip())
    if not tokens:
        return False
    valid = sum(1 for t in tokens if strict_chord_check(t))
    strong = sum(1 for t in tokens if is_strong_chord(t))
    # Require majority valid chords; if only 1 token, allow single-letter chord if it's a chord-only line with font regular or OpusChords
    if len(tokens) == 1:
        t = tokens[0]
        if is_strong_chord(t):
            return True
        if t in ("A", "C", "D", "E", "F", "G", "B") and all(not n.bold for n in row):
            return True
        return False
    return (valid / len(tokens)) >= 0.75 and (strong >= 1 or valid >= 2)


def x_to_char_idx(lyric_row: List[TextNode], joined_text: str, spans: List[Tuple[int, int]], x: int) -> int:
    if not lyric_row or not joined_text:
        return 0
    for node, (s, e) in zip(sorted(lyric_row, key=lambda n: n.left), spans):
        if s == e:
            continue
        left = node.left
        right = node.left + max(1, node.width)
        if x < left:
            return s
        if left <= x <= right:
            frac = (x - left) / max(1, node.width)
            return s + int(round(frac * (e - s)))
    return len(joined_text)


def extract_tipo_a_letra_cifrada(nodes: List[TextNode], page_dims: Dict[int, Tuple[int, int]]) -> Tuple[List[str], List[str], float, List[str]]:
    """Extract Tipo A (alternating chord/lyric lines), handling 1 or 2 columns."""
    all_lines: List[str] = []
    all_chords: List[str] = []
    reasons: List[str] = []
    chord_lines_count = 0
    lyric_lines_count = 0

    by_page: Dict[int, List[TextNode]] = {}
    for n in nodes:
        if is_music_font(n.family) or is_pua_text(n.text):
            continue
        by_page.setdefault(n.page, []).append(n)

    for pnum in sorted(by_page.keys()):
        pnodes = by_page[pnum]
        pw, ph = page_dims.get(pnum, (900, 1200))
        # Detect 2-column layout
        mid_x = pw * 0.48
        left_col = [n for n in pnodes if n.left < mid_x and n.top > 75]
        right_col = [n for n in pnodes if n.left >= mid_x and n.top > 75]
        use_two_cols = len(left_col) >= 6 and len(right_col) >= 6 and all((n.left + n.width) < pw * 0.54 for n in left_col[:10])
        columns = [left_col, right_col] if use_two_cols else [[n for n in pnodes if n.top > 40]]
        if use_two_cols:
            reasons.append(f"two_column_p{pnum}")

        for col_nodes in columns:
            if not col_nodes:
                continue
            rows = group_rows(col_nodes, y_tol=5)
            i = 0
            while i < len(rows):
                row = rows[i]
                row_text = " ".join(n.text.strip() for n in row).strip()
                # Skip footer/header noise
                if re.fullmatch(r"\d+", row_text):
                    i += 1
                    continue
                if re.match(r"^\(?(estribilho|refr[aã]o|coro|estr\.?)\)?[:\s]*$", row_text, re.I):
                    all_lines.append("{comment: Refrão}")
                    i += 1
                    continue
                if is_chord_only_row(row):
                    ch_items = extract_chords_from_row(row)
                    all_chords.extend(sanitize_chord_for_chordpro(c) for _, c in ch_items)
                    chord_lines_count += 1
                    # Pair with next row if it's a lyric row close vertically
                    if i + 1 < len(rows):
                        nxt = rows[i + 1]
                        dy = nxt[0].top - row[0].top
                        if 5 <= dy <= 32 and not is_chord_only_row(nxt):
                            lyric_text, spans = join_score_syllables(nxt)
                            placements = [(x_to_char_idx(nxt, lyric_text, spans, x), c) for x, c in ch_items]
                            all_lines.append(insert_chords_at_positions(lyric_text, placements))
                            lyric_lines_count += 1
                            i += 2
                            continue
                    all_lines.append(" ".join(f"[{sanitize_chord_for_chordpro(c)}]" for _, c in ch_items))
                    i += 1
                else:
                    lyric_text, _ = join_score_syllables(row)
                    if lyric_text and not re.match(r"^(HPD|LCI|CS\s+I|Letra|Mel\.|Música|Trad\.|Arr\.)", lyric_text, re.I):
                        all_lines.append(lyric_text)
                        lyric_lines_count += 1
                    i += 1

    if not all_chords:
        return all_lines, [], 0.0, ["no_chords_in_pdf"]
    ratio = chord_lines_count / max(1, lyric_lines_count)
    score = 0.93 if ratio >= 0.65 and len(all_chords) >= 4 else (0.78 if len(all_chords) >= 3 else 0.55)
    if ratio < 0.65:
        reasons.append("incomplete_stanza_coverage")
    return all_lines, all_chords, round(score, 3), sorted(set(reasons))


def extract_tipo_b_partitura(nodes: List[TextNode], page_dims: Dict[int, Tuple[int, int]], prefer_opus_chords: bool = False) -> Tuple[List[str], List[str], float, List[str]]:
    """Extract Tipo B (score with chords in OpusChords or positioned above staff lyrics)."""
    all_lines: List[str] = []
    all_chords: List[str] = []
    reasons: List[str] = []

    by_page: Dict[int, List[TextNode]] = {}
    for n in nodes:
        if is_music_font(n.family):
            continue
        if not is_chord_font(n.family) and is_pua_text(n.text):
            continue
        by_page.setdefault(n.page, []).append(n)

    has_opus_chords = any(is_chord_font(n.family) for n in nodes)

    for pnum in sorted(by_page.keys()):
        pnodes = by_page[pnum]
        chord_nodes: List[TextNode] = []
        lyric_nodes: List[TextNode] = []

        if has_opus_chords or prefer_opus_chords:
            for n in pnodes:
                if is_chord_font(n.family):
                    # Split multi-chord OpusChords node if any
                    for m in re.finditer(r"\S+", clean_unicode_music(n.text)):
                        tok = m.group(0)
                        if strict_chord_check(tok):
                            chord_nodes.append(TextNode(
                                page=n.page, top=n.top,
                                left=n.left + int((m.start() / max(1, len(n.text))) * max(1, n.width)),
                                width=max(8, int((len(tok) / max(1, len(n.text))) * max(1, n.width))),
                                height=n.height, font_id=n.font_id, family=n.family,
                                size=n.size, bold=n.bold, italic=n.italic, text=tok,
                            ))
                else:
                    t = n.text.strip()
                    if not t or re.fullmatch(r"\d+", t):
                        continue
                    lyric_nodes.append(n)
        else:
            # Generic score (e.g., Anastasia + Verdana): chord nodes are strict chords sitting in chord rows
            rows = group_rows(pnodes, y_tol=5)
            for r in rows:
                if is_chord_only_row(r):
                    for x, ch in extract_chords_from_row(r):
                        chord_nodes.append(TextNode(
                            page=pnum, top=r[0].top, left=x, width=14, height=r[0].height,
                            font_id=r[0].font_id, family=r[0].family, size=r[0].size,
                            bold=False, italic=False, text=ch,
                        ))
                else:
                    for n in r:
                        if n.text.strip():
                            lyric_nodes.append(n)

        if not chord_nodes:
            continue

        # Deduplicate overlapping identical chord tokens (Sibelius OpusChords emits 4x overlaid copies)
        dedup_chords: List[TextNode] = []
        for cn in sorted(chord_nodes, key=lambda z: (z.top, z.left, z.text)):
            if any(
                d.text == cn.text and abs(d.top - cn.top) <= 6 and abs(d.left - cn.left) <= 6
                for d in dedup_chords
            ):
                continue
            dedup_chords.append(cn)
        chord_nodes = dedup_chords

        # Group chord nodes into staff bands (vertical proximity <= 24px)
        chord_bands = group_rows(chord_nodes, y_tol=24)
        lyric_rows = group_rows(lyric_nodes, y_tol=6)

        used_lyric_rows = set()
        for b_idx, cband in enumerate(chord_bands):
            c_top = int(sum(c.top for c in cband) / len(cband))
            next_c_top = int(sum(c.top for c in chord_bands[b_idx + 1]) / len(chord_bands[b_idx + 1])) if b_idx + 1 < len(chord_bands) else 10**6
            # Find lyric rows strictly below this chord band and above next chord band (within reasonable staff distance)
            cand_rows = []
            for li, lr in enumerate(lyric_rows):
                if li in used_lyric_rows:
                    continue
                ly = lr[0].top
                if c_top + 10 <= ly < min(next_c_top - 4, c_top + 180):
                    ltxt = " ".join(x.text.strip() for x in lr).strip()
                    if re.match(r"^(HPD|LCI|CS\s+I|Letra|Mel\.|Música|Trad\.|Arr\.|L\.\s*e\s*mel|port\.|http|www\.)", ltxt, re.I):
                        continue
                    if len(ltxt) < 2:
                        continue
                    cand_rows.append((li, lr))

            if not cand_rows:
                ch_list = [sanitize_chord_for_chordpro(c.text) for c in sorted(cband, key=lambda z: z.left)]
                all_chords.extend(ch_list)
                continue

            # Usually 1st lyric row immediately under the staff aligns directly with chords
            # Keep up to 2 rows if parallel verses share the staff
            for li, lr in cand_rows[:3]:
                used_lyric_rows.add(li)
                lyric_text, spans = join_score_syllables(lr)
                if not lyric_text.strip():
                    continue
                placements = []
                for cn in sorted(cband, key=lambda z: z.left):
                    ch_sym = sanitize_chord_for_chordpro(cn.text)
                    idx = x_to_char_idx(lr, lyric_text, spans, cn.left)
                    placements.append((idx, ch_sym))
                    if li == cand_rows[0][0]:
                        all_chords.append(ch_sym)
                all_lines.append(insert_chords_at_positions(lyric_text, placements))

    if not all_chords:
        return all_lines, [], 0.0, ["no_chords_in_pdf"]
    chorded_lines = sum(1 for ln in all_lines if "[" in ln)
    if chorded_lines == 0:
        return all_lines, all_chords, 0.45, ["chords_without_aligned_lyrics"]
    score = 0.88 if has_opus_chords and chorded_lines >= 3 else (0.82 if chorded_lines >= 3 else 0.60)
    if chorded_lines < 3:
        reasons.append("few_chorded_lines")
    if not has_opus_chords:
        reasons.append("non_opus_chords_font")
    return all_lines, all_chords, round(score, 3), sorted(set(reasons))


def format_cho(title: str, subtitle: str, key: Optional[str], metas: Dict[str, str], body_lines: List[str], score: float) -> str:
    header = [f"{{title: {title}}}"]
    if subtitle:
        header.append(f"{{subtitle: {subtitle}}}")
    if key:
        header.append(f"{{key: {key}}}")
    for k, v in metas.items():
        if v is not None and str(v).strip():
            header.append(f"{{meta: {k} {v}}}")
    header.append(f"{{meta: status {'approved' if score > 0.90 else 'draft'}}}")
    header.append(f"{{meta: confidence_score {score:.3f}}}")
    body = "\n".join(body_lines).strip()
    return "\n".join(header) + "\n\n" + body + "\n"


def write_report(name: str, entries: List[dict]) -> dict:
    total = len(entries)
    approved = sum(1 for e in entries if e["score"] > 0.90)
    draft = sum(1 for e in entries if 0.0 < e["score"] <= 0.90)
    no_chords = sum(1 for e in entries if e["score"] == 0.0)
    summary = {
        "source": name,
        "total_processed": total,
        "approved_gt_90": approved,
        "draft_le_90": draft,
        "no_chords_skipped": no_chords,
    }
    json_path = REPORTS_DIR / f"{name}_report.json"
    csv_path = REPORTS_DIR / f"{name}_report.csv"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "items": entries}, f, ensure_ascii=False, indent=2)
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "title", "mode", "score", "status", "chord_count", "key", "reasons", "source_pdf"])
        w.writeheader()
        for e in entries:
            w.writerow({
                "file": e.get("file", ""),
                "title": e.get("title", ""),
                "mode": e.get("mode", ""),
                "score": e.get("score", 0.0),
                "status": "approved" if e.get("score", 0.0) > 0.90 else ("skipped" if e.get("score", 0.0) == 0.0 else "draft"),
                "chord_count": e.get("chord_count", 0),
                "key": e.get("key") or "",
                "reasons": ";".join(e.get("reasons", [])),
                "source_pdf": e.get("source_pdf", ""),
            })
    print(f"[{name}] summary:", json.dumps(summary, ensure_ascii=False))
    return summary


# ---------- Source 1: webcrap2 (legado) ----------

def process_webcrap2(cross: dict) -> dict:
    with open(ROOT / "webcrap2-livro-canto/output/legado-hinos.json", encoding="utf-8") as f:
        legado = json.load(f)
    pdfs_root = ROOT / "webcrap2-livro-canto/output/pdfs"
    out_dir = OUT_DIR / "legado"
    items = []

    for slug_dir in sorted(p for p in pdfs_root.iterdir() if p.is_dir()):
        slug = slug_dir.name
        meta_h = legado.get(slug, {})
        title = meta_h.get("title") or slug.replace("-", " ").title()
        hpd_num = meta_h.get("hpdNum")
        lci_num = meta_h.get("lciNum")
        authors_d = meta_h.get("authors") or {}
        sub_parts = []
        if authors_d.get("lyrics"):
            sub_parts.append(f"L: {authors_d['lyrics']}")
        if authors_d.get("music"):
            sub_parts.append(f"M: {authors_d['music']}")
        subtitle = " | ".join(sub_parts)

        pdfs = sorted(slug_dir.glob("*.pdf"))
        for pdf in pdfs:
            bn_low = pdf.name.lower()
            if "metais" in bn_low:
                continue
            nodes, dims = parse_pdf_xml(pdf)
            if not nodes:
                items.append({
                    "file": "", "title": title, "mode": "scanned_needs_ocr",
                    "score": 0.0, "chord_count": 0, "key": None,
                    "reasons": ["empty_xml_needs_ocr"], "source_pdf": str(pdf.relative_to(ROOT)),
                })
                continue

            is_tipo_a = ("letra-cifrada" in bn_low or "letra_cifrada" in bn_low or ("cifra" in bn_low and "partitura" not in bn_low))
            if is_tipo_a:
                body, chords, score, reasons = extract_tipo_a_letra_cifrada(nodes, dims)
                mode = "tipo_a_letra_cifrada"
            else:
                body, chords, score, reasons = extract_tipo_b_partitura(nodes, dims)
                mode = "tipo_b_partitura"

            if not chords:
                items.append({
                    "file": "", "title": title, "mode": mode,
                    "score": 0.0, "chord_count": 0, "key": None,
                    "reasons": reasons or ["no_chords_in_pdf"], "source_pdf": str(pdf.relative_to(ROOT)),
                })
                continue

            variant = slugify(pdf.stem, 40)
            prefix = f"hpd-{int(hpd_num):03d}-" if hpd_num is not None else "legado-"
            out_name = f"{prefix}{slugify(slug, 35)}__{variant}.cho"
            key = guess_key_from_chords(chords)
            metas = {"source": "webcrap2_legado"}
            if hpd_num is not None:
                metas["hpd"] = str(hpd_num)
            if lci_num is not None:
                metas["lci"] = str(lci_num)
            metas["variant"] = variant
            cho_text = format_cho(title, subtitle, key, metas, body, score)
            (out_dir / out_name).write_text(cho_text, encoding="utf-8")
            items.append({
                "file": out_name, "title": title, "mode": mode,
                "score": score, "chord_count": len(chords), "key": key,
                "reasons": reasons, "source_pdf": str(pdf.relative_to(ROOT)),
            })

    return write_report("legado", items)


# ---------- Source 2: webcrap3 (kilchb.de) ----------

def process_webcrap3() -> dict:
    with open(ROOT / "webcrap3-livro-canto/output/queue.json", encoding="utf-8") as f:
        queue = json.load(f)
    # Build filename -> title map
    fn_title: Dict[str, str] = {}
    for g in queue:
        t = g.get("title") or ""
        for a in g.get("selectedAssets", []):
            bn = os.path.basename(a.get("pdfPath", ""))
            sec = a.get("sectionPath", "").replace(".html", "").replace(".php", "")
            if bn:
                fn_title[bn] = t
                fn_title[f"{sec}__{bn}"] = t

    pdfs_root = ROOT / "webcrap3-livro-canto/output/pdfs"
    out_dir = OUT_DIR / "wc3"
    items = []

    for pdf in sorted(pdfs_root.glob("*.pdf")):
        title = fn_title.get(pdf.name)
        nodes, dims = parse_pdf_xml(pdf)
        if not nodes:
            items.append({
                "file": "", "title": title or pdf.stem, "mode": "scanned_needs_ocr",
                "score": 0.0, "chord_count": 0, "key": None,
                "reasons": ["empty_xml_needs_ocr"], "source_pdf": str(pdf.relative_to(ROOT)),
            })
            continue
        if not title:
            # Largest font text on page 1 top region
            p1_top = [n for n in nodes if n.page == 1 and not is_music_font(n.family) and not is_chord_font(n.family) and n.top < 120]
            if p1_top:
                title = max(p1_top, key=lambda n: n.size).text.strip()
            else:
                title = pdf.stem.split("__")[-1].replace("_", " ").title()

        body, chords, score, reasons = extract_tipo_b_partitura(nodes, dims, prefer_opus_chords=True)
        if not chords:
            items.append({
                "file": "", "title": title, "mode": "tipo_b_opuschords",
                "score": 0.0, "chord_count": 0, "key": None,
                "reasons": reasons or ["no_chords_in_pdf"], "source_pdf": str(pdf.relative_to(ROOT)),
            })
            continue

        out_name = f"wc3-{slugify(pdf.stem, 60)}.cho"
        key = guess_key_from_chords(chords)
        metas = {"source": "webcrap3_kilchb", "pdf": pdf.name}
        cho_text = format_cho(title, "", key, metas, body, score)
        (out_dir / out_name).write_text(cho_text, encoding="utf-8")
        items.append({
            "file": out_name, "title": title, "mode": "tipo_b_opuschords",
            "score": score, "chord_count": len(chords), "key": key,
            "reasons": reasons, "source_pdf": str(pdf.relative_to(ROOT)),
        })

    return write_report("wc3", items)


# ---------- Source 3: CEG (cantando_em_grupos.pdf) ----------

def process_ceg(cross: dict) -> dict:
    ceg_pdf = ROOT / "webcrap3-livro-canto/cantando_em_grupos.pdf"
    out_dir = OUT_DIR / "ceg"
    # Build pdfPage -> entry info map (can have multiple short canons per page)
    by_pdf_page: Dict[int, List[dict]] = {}
    for e in cross.get("ceg", []):
        by_pdf_page.setdefault(e["pdfPage"], []).append(e)

    items = []
    for pdf_p in range(5, 118):
        entries = by_pdf_page.get(pdf_p, [])
        printed_p = pdf_p - 2
        if entries:
            title = " / ".join(e["title"] for e in entries)
            lci_nums = sorted({ln for e in entries for ln in e.get("lciNums", [])})
            hpd_nums = sorted({hn for e in entries for hn in e.get("hpdNums", [])})
            cs_refs = sorted({cr for e in entries for cr in e.get("csRefs", [])})
        else:
            title = f"CEG p.{printed_p}"
            lci_nums, hpd_nums, cs_refs = [], [], []

        nodes, dims = parse_pdf_xml(ceg_pdf, first_page=pdf_p, last_page=pdf_p)
        if not nodes:
            continue

        body, chords, score, reasons = extract_tipo_b_partitura(nodes, dims, prefer_opus_chords=True)
        if not chords:
            items.append({
                "file": "", "title": title, "mode": "ceg_opuschords",
                "score": 0.0, "chord_count": 0, "key": None,
                "reasons": reasons or ["no_chords_in_pdf"], "source_pdf": f"cantando_em_grupos.pdf#page={pdf_p}",
            })
            continue

        # Also extract clean full lyrics block above the first OpusChords node for completeness
        chord_tops = [n.top for n in nodes if is_chord_font(n.family)]
        first_chord_top = min(chord_tops) if chord_tops else 9999
        top_lyrics_nodes = [
            n for n in nodes
            if not is_music_font(n.family) and not is_chord_font(n.family)
            and not is_pua_text(n.text)
            and 60 <= n.top < first_chord_top - 40
        ]
        # Append extra lyrics as plain reference stanza if score only had verse 1
        top_rows = group_rows(top_lyrics_nodes, y_tol=6)
        extra_lyrics = []
        for tr in top_rows:
            lt = " ".join(x.text.strip() for x in tr).strip()
            if re.match(r"^(LCI|HPD|CS\s+I)\s+\d+$", lt):
                continue
            if lt == title or re.fullmatch(r"\d+", lt):
                continue
            if len(lt) > 3:
                extra_lyrics.append(lt)

        # Slightly raise CEG score if clean full lyrics were extracted too
        if extra_lyrics and score >= 0.85:
            score = min(0.92, round(score + 0.04, 3))

        full_body = body[:]
        if extra_lyrics:
            full_body.append("")
            full_body.append("{comment: Letra completa (referência)}")
            full_body.extend(extra_lyrics)
            if "extra_lyrics_unprojected" not in reasons:
                reasons.append("extra_lyrics_unprojected")

        out_name = f"ceg-p{printed_p:03d}-{slugify(title, 40)}.cho"
        key = guess_key_from_chords(chords)
        metas = {"source": "ceg", "ceg_page": str(printed_p)}
        if lci_nums:
            metas["lci"] = ",".join(str(x) for x in lci_nums)
        if hpd_nums:
            metas["hpd"] = ",".join(str(x) for x in hpd_nums)
        if cs_refs:
            metas["cs"] = ";".join(cs_refs)
        sub = f"CEG p.{printed_p}" + (f" | LCI {','.join(map(str, lci_nums))}" if lci_nums else "")
        cho_text = format_cho(title, sub, key, metas, full_body, score)
        (out_dir / out_name).write_text(cho_text, encoding="utf-8")
        items.append({
            "file": out_name, "title": title, "mode": "ceg_opuschords",
            "score": score, "chord_count": len(chords), "key": key,
            "reasons": sorted(set(reasons)), "source_pdf": f"cantando_em_grupos.pdf#page={pdf_p}",
        })

    return write_report("ceg", items)


def main():
    with open(OUT_DIR / "cross_index.json", encoding="utf-8") as f:
        cross = json.load(f)
    s1 = process_webcrap2(cross)
    s2 = process_webcrap3()
    s3 = process_ceg(cross)
    print("\n=== ALL DIGITAL SOURCES COMPLETE ===")
    print(json.dumps([s1, s2, s3], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
