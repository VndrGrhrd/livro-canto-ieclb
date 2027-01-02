#!/usr/bin/env python3
"""Step 2 — OpenCV staff-band chord cropper + Tesseract OCR for CONGRENAJE 2025 draft .cho files.

Fixes from visual audit (p.10 missing 2 `Am` chords):
1. Detects ALL horizontal 5-line staves using `row_sum > 0.25 * width` (not 0.40!).
2. Masks out the left margin (treble clef / key signature / time signature / measure number).
3. Crops the clean white strip STRICTLY above each staff (`[top - strip_h, top - 2]`).
4. Runs Tesseract `--psm 7` (single line) with strict chord whitelist and 3x bicubic upscale.
5. NEVER overwrites files marked `{meta: status reviewed}` (e.g., p.10 stays untouched).
6. Projects the recovered ordered chords cleanly onto the digital original lyrics block.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pytesseract

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
SCRIPTS_DIR = ROOT / "livro-canto-ieclb/scripts"
SKILL_SCRIPTS = ROOT / "livro-canto-ieclb/.agents/skills/chordpro-ocr-skill/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SKILL_SCRIPTS))

from normalize_chords import is_chord_token, sanitize_chord_for_chordpro  # type: ignore
from chord_extractor.lyrics_reconciler import CanonicalSection, insert_chords_into_line  # type: ignore
from chord_extractor.stanza_projector import _syllabify_clean_mapped, project_missing_stanzas  # type: ignore

STAGING_CONG = SCRIPTS_DIR / "output_staging/congrenaje"
SCORES_CONG = SCRIPTS_DIR / "output_staging/scores/congrenaje"
REPORTS = SCRIPTS_DIR / "output_staging/reports"
CONG_PDF = ROOT / "Cancioneiro-E-BOOK-CONGRENAJE-2025.pdf"

CHORD_WHITELIST = "ABCDEFGmb#susadddimaug012345679()/M+"
CHORD_CFG = f"--psm 7 --oem 3 -c tessedit_char_whitelist={CHORD_WHITELIST}"


def is_reviewed(cho_path: Path) -> bool:
    return cho_path.exists() and "{meta: status reviewed}" in cho_path.read_text(encoding="utf-8", errors="ignore")


def detect_staves(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Detect horizontal 5-line staves returning list of (top_y, bot_y, x_left, x_right)."""
    h, w = gray.shape
    _, bw = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)
    row_sum = np.sum(bw > 0, axis=1)
    # 0.25 * w captures narrower/centered staves reliably
    staff_rows = np.where(row_sum > w * 0.25)[0]
    if len(staff_rows) == 0:
        return []

    staves = []
    cur = []
    for y in staff_rows:
        if not cur or y - cur[-1] <= 22:
            cur.append(int(y))
        else:
            if len(cur) >= 5 and (cur[-1] - cur[0]) >= 18:
                top_y, bot_y = cur[0], cur[-1]
                # Find horizontal span of staff lines
                band = bw[top_y:bot_y + 1, :]
                col_sum = np.sum(band > 0, axis=0)
                xs = np.where(col_sum >= 3)[0]
                if len(xs) > 10:
                    staves.append((top_y, bot_y, int(xs[0]), int(xs[-1])))
            cur = [int(y)]
    if cur and len(cur) >= 5 and (cur[-1] - cur[0]) >= 18:
        top_y, bot_y = cur[0], cur[-1]
        band = bw[top_y:bot_y + 1, :]
        col_sum = np.sum(band > 0, axis=0)
        xs = np.where(col_sum >= 3)[0]
        if len(xs) > 10:
            staves.append((top_y, bot_y, int(xs[0]), int(xs[-1])))
    return staves


def ocr_chords_from_png(png_path: Path) -> list[str]:
    gray = cv2.imread(str(png_path), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        return []
    staves = detect_staves(gray)
    all_chords: list[str] = []
    for top_y, bot_y, x0, x1 in staves:
        staff_h = bot_y - top_y
        # Clean strip strictly above the staff (skip treble clef & time sig on left 7% of staff width)
        strip_h = max(34, int(staff_h * 0.95))
        y0 = max(0, top_y - strip_h)
        y1 = max(0, top_y - 3)
        x_start = min(x1 - 20, x0 + int((x1 - x0) * 0.06))
        if y1 - y0 < 12 or x1 - x_start < 40:
            continue
        crop = gray[y0:y1, x_start:x1]
        # Mask out very light anti-aliased noise and upscale 3x for crisp small chord text
        crop_up = cv2.resize(crop, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
        _, crop_bin = cv2.threshold(crop_up, 200, 255, cv2.THRESH_BINARY)
        # Pad with white border (improves Tesseract --psm 7 edge recall)
        crop_pad = cv2.copyMakeBorder(crop_bin, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        txt = pytesseract.image_to_string(crop_pad, lang="eng", config=CHORD_CFG).strip()
        for raw_tok in txt.split():
            tok = raw_tok.strip(".,;|'\"")
            if not tok:
                continue
            # Light OCR cleanup
            if tok[0] == "0" and len(tok) <= 4:
                tok = "D" + tok[1:]
            elif tok[0] == "8" and len(tok) <= 4:
                tok = "B" + tok[1:]
            if is_chord_token(tok) and tok not in ("I", "M", "O"):
                all_chords.append(sanitize_chord_for_chordpro(tok))
    return all_chords


def parse_digital_lyrics(start_p: int, end_p: int, title: str) -> tuple[str, list[CanonicalSection]]:
    dig_txt = subprocess.check_output(
        ["pdftotext", "-f", str(start_p), "-l", str(end_p), str(CONG_PDF), "-"],
        stderr=subprocess.DEVNULL,
    ).decode("utf-8", "ignore")
    subtitle = ""
    raw_lines = []
    for ln in dig_txt.splitlines():
        s = ln.strip()
        if not s or re.fullmatch(r"\d+", s) or s.upper() == "VOLTAR":
            continue
        if re.match(r"^(?:L\s*e\s*M:|L:|M:|T:|Letra|Música|Trad)", s, re.I):
            if not subtitle:
                subtitle = s
            continue
        if s.upper() == title.upper().split("/")[0].strip():
            continue
        raw_lines.append(s)

    sections: list[CanonicalSection] = []
    cur_kind, cur_num = "verse", 0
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

    for s in raw_lines:
        if re.match(r"^\(?(estribilho|refr[aã]o|coro|estr\.?)\)?[:\s]*$", s, re.I):
            flush()
            cur_kind, cur_num = "chorus", 0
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
    return subtitle, sections


def distribute_chords(sec: CanonicalSection, chords: list[str]) -> bool:
    spans = []
    for li, ln in enumerate(sec.lines):
        sp, _ = _syllabify_clean_mapped(ln)
        for _syl, orig_s, _orig_e in sp:
            spans.append((li, orig_s))
    if not spans or not chords:
        return False
    n_sp, n_ch = len(spans), len(chords)
    ch_per_line: list[list[tuple[int, str]]] = [[] for _ in sec.lines]
    prev_idx = -1
    for i, ch in enumerate(chords):
        t_idx = 0 if n_ch == 1 else int(round((i / (n_ch - 1)) * (n_sp - 1)))
        if t_idx <= prev_idx and prev_idx + 1 < n_sp:
            t_idx = prev_idx + 1
        t_idx = max(0, min(n_sp - 1, t_idx))
        prev_idx = t_idx
        li, orig_s = spans[t_idx]
        ch_per_line[li].append((orig_s, ch))
    sec.chords_per_line = ch_per_line
    sec.chorded_lines = [insert_chords_into_line(ln, ch_per_line[i]) for i, ln in enumerate(sec.lines)]
    sec.source = "pdf"
    sec.similarity = 0.85
    return True


def main():
    with open(REPORTS / "congrenaje_report.json", encoding="utf-8") as f:
        rep = json.load(f)
    entries = []
    for it in rep.get("items", []):
        m = re.search(r"#page=(\d+)$", it.get("source_pdf", ""))
        if m and it.get("file"):
            entries.append((int(m.group(1)), it))
    entries.sort(key=lambda x: x[0])

    updated = 0
    skipped_reviewed = 0
    improved_chord_count = 0
    items = []

    for i, (start_p, it) in enumerate(entries):
        cho_fn = it["file"]
        cho_path = STAGING_CONG / cho_fn
        if is_reviewed(cho_path):
            skipped_reviewed += 1
            items.append({"file": cho_fn, "status": "reviewed_preserved"})
            continue

        end_p = entries[i + 1][0] - 1 if i + 1 < len(entries) else 107
        end_p = max(start_p, min(end_p, start_p + 2))
        stem = Path(cho_fn).stem

        # Collect exported PNGs for this song
        pngs = sorted(SCORES_CONG.glob(f"{stem}-p*.png"))
        new_chords: list[str] = []
        for png in pngs:
            new_chords.extend(ocr_chords_from_png(png))

        old_count = int(it.get("chord_count", 0))
        if not new_chords:
            items.append({"file": cho_fn, "status": "no_new_chords", "old_count": old_count, "new_count": 0})
            continue
        # Only replace if staff-band OCR found meaningful chords (>= 2 and >= 50% of old count)
        if len(new_chords) < max(2, int(old_count * 0.5)):
            items.append({"file": cho_fn, "status": "kept_previous", "old_count": old_count, "new_count": len(new_chords)})
            continue

        title = it.get("title") or stem
        subtitle, sections = parse_digital_lyrics(start_p, end_p, title)
        if not sections:
            continue
        v1 = next((s for s in sections if s.kind == "verse" and s.stanza_num == 1), sections[0])
        if not distribute_chords(v1, new_chords):
            continue
        proj_idxs = project_missing_stanzas(sections)

        key_m = re.match(r"^([A-G](?:#|b)?m?)", new_chords[-1])
        key = key_m.group(1) if key_m else None
        header = [f"{{title: {title}}}"]
        if subtitle:
            header.append(f"{{subtitle: {subtitle}}}")
        if key:
            header.append(f"{{key: {key}}}")
        header += [
            "{meta: source congrenaje_2025}",
            f"{{meta: cong_page {start_p}}}",
            "{meta: status draft}",
            "{meta: ocr_method opencv_staff_band_psm7}",
        ]
        proj_nums = [str(sections[idx].stanza_num or (idx + 1)) for idx in proj_idxs]
        if proj_nums:
            header.append(f"{{meta: stanzas_projected {','.join(proj_nums)}}}")

        blocks = []
        for sec in sections:
            if sec.kind == "chorus":
                blocks.append("{comment: Refrão}\n" + "\n".join(sec.chorded_lines))
            else:
                blocks.append("\n".join(sec.chorded_lines))

        cho_path.write_text("\n".join(header) + "\n\n" + "\n\n".join(blocks) + "\n", encoding="utf-8")
        updated += 1
        if len(new_chords) > old_count:
            improved_chord_count += 1
        items.append({
            "file": cho_fn,
            "status": "updated",
            "old_count": old_count,
            "new_count": len(new_chords),
            "key": key,
            "stanzas_projected": proj_nums,
        })

    out_rep = REPORTS / "congrenaje_step2_report.json"
    with open(out_rep, "w", encoding="utf-8") as f:
        json.dump({
            "updated": updated,
            "skipped_reviewed": skipped_reviewed,
            "improved_chord_count": improved_chord_count,
            "items": items,
        }, f, ensure_ascii=False, indent=2)
    print(f"[CONGRENAJE Step 2] updated={updated}, skipped_reviewed={skipped_reviewed}, improved_chord_count={improved_chord_count}")


if __name__ == "__main__":
    main()
