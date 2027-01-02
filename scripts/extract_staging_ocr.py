#!/usr/bin/env python3
"""OCR pipeline (run inside `distrobox enter ocr`) for:
1. Cancioneiro-E-BOOK-CONGRENAJE-2025.pdf (hybrid: digital title/author/lyrics + OpenCV/Tesseract TSV on rasterized score images).
2. Scanned score PDFs from webcrap2 (Cantate Domino / avulsas) and webcrap3 (4v__4v_220.pdf).

Outputs .cho files into output_staging/congrenaje/, output_staging/legado/, output_staging/wc3/
and reports into output_staging/reports/.
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import pytesseract

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
SKILL_SCRIPTS = ROOT / "livro-canto-ieclb/.agents/skills/chordpro-ocr-skill/scripts"
sys.path.insert(0, str(SKILL_SCRIPTS))

from normalize_chords import is_chord_token, sanitize_chord_for_chordpro  # type: ignore
from pt_syllabify import snap_to_syllable_start  # type: ignore

OUT_DIR = ROOT / "livro-canto-ieclb/scripts/output_staging"
REPORTS_DIR = OUT_DIR / "reports"
for sub in ("legado", "wc3", "congrenaje", "reports"):
    (OUT_DIR / sub).mkdir(parents=True, exist_ok=True)


def slugify(s: str, max_len: int = 50) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:max_len].strip("-") or "sem-titulo"


def fix_ocr_chord(raw: str) -> Optional[str]:
    """Conservative OCR cleanup for chord symbols (follows ocr-distrobox.md)."""
    t = raw.strip().strip(".,;:!?|'\"`´")
    if not t or len(t) > 12:
        return None
    # Common substitutions only when pattern matches chord grammar
    t = t.replace("♯", "#").replace("♭", "b").replace("º", "dim").replace("°", "dim")
    if t.startswith("(") and t.endswith(")"):
        t = t[1:-1].strip()
    if is_chord_token(t):
        return sanitize_chord_for_chordpro(t)
    # Try fixing '0' -> 'D' or '8' -> 'B' or 'l'/'I' -> '/' in short tokens
    cand = t
    if cand[0] == "0" and len(cand) <= 4:
        cand = "D" + cand[1:]
    elif cand[0] == "8" and len(cand) <= 4:
        cand = "B" + cand[1:]
    if "/" not in cand and re.match(r"^[A-G][#b]?[lI][A-G][#b]?$", cand):
        cand = re.sub(r"[lI]", "/", cand)
    if is_chord_token(cand):
        return sanitize_chord_for_chordpro(cand)
    return None


def is_strong_chord(ch: str) -> bool:
    return ch not in ("A", "E", "O")


def preprocess_score_image(img_path: Path) -> np.ndarray:
    """Grayscale + gentle upscale + horizontal staff-line suppression option."""
    img = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise RuntimeError(f"Failed to read {img_path}")
    # Upscale 2x if image is 200 DPI (small chord symbols like D7, F#m benefit hugely)
    h, w = img.shape[:2]
    if w < 1800:
        img = cv2.resize(img, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    # Gentle binary clean-up preserving thin sharps/flats
    _, thr = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return thr


def suppress_staff_lines(bin_img: np.ndarray) -> np.ndarray:
    """Remove long horizontal musical staff lines so Tesseract reads chords and lyrics cleanly."""
    inv = 255 - bin_img
    # Detect long horizontal lines (> 8% of image width)
    w = inv.shape[1]
    horiz_k = cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, int(w * 0.08)), 1))
    lines = cv2.morphologyEx(inv, cv2.MORPH_OPEN, horiz_k, iterations=1)
    # Subtract staff lines carefully
    cleaned_inv = cv2.subtract(inv, lines)
    return 255 - cleaned_inv


def run_tsv_ocr(img_arr: np.ndarray, lang: str = "por+eng", psm: int = 6) -> List[dict]:
    """Run Tesseract TSV and return word boxes with confidence."""
    data = pytesseract.image_to_data(
        img_arr,
        lang=lang,
        config=f"--psm {psm} --oem 3",
        output_type=pytesseract.Output.DICT,
    )
    words = []
    n = len(data["text"])
    for i in range(n):
        txt = (data["text"][i] or "").strip()
        if not txt:
            continue
        try:
            conf = float(data["conf"][i])
        except Exception:
            conf = -1.0
        if conf < 0:
            continue
        words.append({
            "text": txt,
            "left": int(data["left"][i]),
            "top": int(data["top"][i]),
            "width": int(data["width"][i]),
            "height": int(data["height"][i]),
            "conf": conf,
            "line_num": (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i])),
        })
    return words


def extract_chords_from_tsv(words: List[dict]) -> Tuple[List[str], List[float], List[str]]:
    """Extract ordered chord sequence and aligned lyric lines from Tesseract TSV boxes."""
    if not words:
        return [], [], []
    # Group boxes into visual rows by vertical center
    words_sorted = sorted(words, key=lambda w: (w["top"], w["left"]))
    rows: List[List[dict]] = []
    cur = [words_sorted[0]]
    cur_y = words_sorted[0]["top"]
    for w in words_sorted[1:]:
        if abs(w["top"] - cur_y) <= max(14, int(cur[0]["height"] * 0.7)):
            cur.append(w)
            cur_y = int(sum(x["top"] for x in cur) / len(cur))
        else:
            rows.append(sorted(cur, key=lambda x: x["left"]))
            cur = [w]
            cur_y = w["top"]
    rows.append(sorted(cur, key=lambda x: x["left"]))

    all_chords: List[str] = []
    chord_confs: List[float] = []
    chord_rows: List[Tuple[int, List[Tuple[int, str, float]]]] = []
    lyric_rows: List[Tuple[int, List[dict]]] = []

    for r in rows:
        # Filter obviously noisy low-conf punctuation tokens
        valid_tokens = [w for w in r if re.search(r"[A-Za-zÀ-ÿ0-9]", w["text"])]
        if not valid_tokens:
            continue
        parsed_chords = []
        for w in valid_tokens:
            ch = fix_ocr_chord(w["text"])
            if ch and w["conf"] >= 35:
                parsed_chords.append((w["left"], ch, w["conf"]))
        ratio = len(parsed_chords) / len(valid_tokens)
        strong_count = sum(1 for _, ch, _ in parsed_chords if is_strong_chord(ch))

        if parsed_chords and (ratio >= 0.65 and (strong_count >= 1 or len(parsed_chords) >= 2) or (len(valid_tokens) == 1 and strong_count == 1)):
            y = int(sum(w["top"] for w in r) / len(r))
            chord_rows.append((y, parsed_chords))
            for _, ch, cf in parsed_chords:
                all_chords.append(ch)
                chord_confs.append(cf)
        else:
            # Keep plausible lyric rows (ignore pure notehead junk)
            alpha_words = [w for w in valid_tokens if len(re.findall(r"[A-Za-zÀ-ÿ]", w["text"])) >= 2 and w["conf"] >= 40]
            if len(alpha_words) >= 2:
                y = int(sum(w["top"] for w in r) / len(r))
                lyric_rows.append((y, alpha_words))

    # Build aligned ChordPro-style lines from chord_rows + nearest lyric_row below
    body_lines: List[str] = []
    used_lyrics = set()
    for cy, ch_items in chord_rows:
        # Find nearest lyric row below
        best_li = None
        for li, (ly, lwords) in enumerate(lyric_rows):
            if li in used_lyrics:
                continue
            if cy + 20 <= ly <= cy + 450:
                best_li = li
                break
        if best_li is None:
            body_lines.append(" ".join(f"[{ch}]" for _, ch, _ in ch_items))
            continue
        used_lyrics.add(best_li)
        _, lwords = lyric_rows[best_li]
        # Rejoin lyric line roughly preserving x positions
        lyric_parts = []
        spans = []
        pos = 0
        for lw in lwords:
            if pos > 0:
                lyric_parts.append(" ")
                pos += 1
            t = lw["text"]
            start = pos
            lyric_parts.append(t)
            pos += len(t)
            spans.append((start, pos, lw["left"], lw["left"] + max(1, lw["width"])))
        lyric_text = "".join(lyric_parts)
        placements = []
        for cx, ch, _ in ch_items:
            idx = len(lyric_text)
            for s, e, x0, x1 in spans:
                if cx < x0:
                    idx = s
                    break
                if x0 <= cx <= x1:
                    frac = (cx - x0) / max(1, x1 - x0)
                    idx = s + int(round(frac * (e - s)))
                    break
            pos_snap = max(0, min(len(lyric_text), idx))
            if pos_snap < len(lyric_text):
                try:
                    pos_snap = snap_to_syllable_start(lyric_text, pos_snap)
                except Exception:
                    pass
            placements.append((pos_snap, ch))
        placements.sort(key=lambda t: t[0])
        out = []
        cursor = 0
        for p, ch in placements:
            if p > cursor:
                out.append(lyric_text[cursor:p])
                cursor = p
            out.append(f"[{ch}]")
        out.append(lyric_text[cursor:])
        body_lines.append("".join(out))

    return all_chords, chord_confs, body_lines


def guess_key_from_chords(chords: List[str]) -> Optional[str]:
    if not chords:
        return None
    m = re.match(r"^([A-G](?:#|b)?m?)", sanitize_chord_for_chordpro(chords[-1]))
    return m.group(1) if m else None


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
    return "\n".join(header) + "\n\n" + "\n".join(body_lines).strip() + "\n"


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
    with open(REPORTS_DIR / f"{name}_report.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "items": entries}, f, ensure_ascii=False, indent=2)
    with open(REPORTS_DIR / f"{name}_report.csv", "w", encoding="utf-8", newline="") as f:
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


# ---------- 1. CONGRENAJE 2025 ----------

def process_congrenaje() -> dict:
    with open(OUT_DIR / "cross_index.json", encoding="utf-8") as f:
        cross = json.load(f)
    cong_pdf = ROOT / "Cancioneiro-E-BOOK-CONGRENAJE-2025.pdf"
    out_dir = OUT_DIR / "congrenaje"

    entries = cross.get("congrenaje", [])
    # Sort by page so we know page ranges (some songs span 2 pages)
    entries_sorted = sorted(entries, key=lambda e: e["page"])
    items = []

    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        for idx, e in enumerate(entries_sorted):
            title = e["title"]
            start_p = int(e["page"])
            end_p = int(entries_sorted[idx + 1]["page"]) - 1 if idx + 1 < len(entries_sorted) else 107
            end_p = max(start_p, min(end_p, start_p + 2))
            lci_nums = e.get("lciNums", [])

            # 1. Digital text (author + clean full lyrics)
            dig_txt = subprocess.check_output(
                ["pdftotext", "-f", str(start_p), "-l", str(end_p), str(cong_pdf), "-"],
                stderr=subprocess.DEVNULL,
            ).decode("utf-8", "ignore")
            dig_lines = []
            subtitle = ""
            for ln in dig_txt.splitlines():
                ls = ln.strip()
                if not ls or re.fullmatch(r"\d+", ls) or ls.upper() == "VOLTAR":
                    continue
                if re.match(r"^(L\s*e\s*M:|L:|M:|T:|Letra|Música|Trad)", ls) and not subtitle:
                    subtitle = ls
                    continue
                if ls.upper() == title.upper().split("/")[0].strip():
                    continue
                dig_lines.append(ls)

            # 2. Extract embedded large raster score images from these pages & run OCR
            all_chords: List[str] = []
            all_confs: List[float] = []
            ocr_body: List[str] = []
            for pnum in range(start_p, end_p + 1):
                prefix = tmp / f"p{pnum}_img"
                subprocess.run(
                    ["pdfimages", "-png", "-f", str(pnum), "-l", str(pnum), str(cong_pdf), str(prefix)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                # Filter to the large score image (skip QR code 196x197 and footer icon 73x120)
                score_imgs = []
                for im_p in sorted(tmp.glob(f"p{pnum}_img*.png")):
                    im_cv = cv2.imread(str(im_p), cv2.IMREAD_GRAYSCALE)
                    if im_cv is not None and im_cv.shape[1] >= 500 and im_cv.shape[0] >= 300:
                        score_imgs.append(im_p)
                for im_p in score_imgs:
                    try:
                        proc = preprocess_score_image(im_p)
                        cleaned = suppress_staff_lines(proc)
                        words = run_tsv_ocr(cleaned, lang="por+eng", psm=6)
                        ch, cf, bl = extract_chords_from_tsv(words)
                        all_chords.extend(ch)
                        all_confs.extend(cf)
                        ocr_body.extend(bl)
                    except Exception:
                        continue

            if not all_chords:
                items.append({
                    "file": "", "title": title, "mode": "ocr_hybrid_congrenaje",
                    "score": 0.0, "chord_count": 0, "key": None,
                    "reasons": ["no_chords_detected_ocr"], "source_pdf": f"Cancioneiro-E-BOOK-CONGRENAJE-2025.pdf#page={start_p}",
                })
                continue

            mean_conf = (sum(all_confs) / len(all_confs)) if all_confs else 0.0
            # Cap OCR-derived score at 0.85 so it always gets user visual check per skill rule
            score = round(min(0.85, max(0.35, (mean_conf / 100.0) * 0.90)), 3)
            reasons = ["ocr_tesseract_tsv", f"ocr_mean_conf_{mean_conf:.0f}"]
            body = ocr_body[:]
            if dig_lines:
                body.append("")
                body.append("{comment: Letra completa (texto digital original)}")
                body.extend(dig_lines)
                reasons.append("digital_lyrics_attached")

            out_name = f"cong-p{start_p:03d}-{slugify(title, 42)}.cho"
            key = guess_key_from_chords(all_chords)
            metas = {"source": "congrenaje_2025", "cong_page": str(start_p)}
            if lci_nums:
                metas["lci"] = ",".join(str(x) for x in lci_nums)
            cho_text = format_cho(title, subtitle, key, metas, body, score)
            (out_dir / out_name).write_text(cho_text, encoding="utf-8")
            items.append({
                "file": out_name, "title": title, "mode": "ocr_hybrid_congrenaje",
                "score": score, "chord_count": len(all_chords), "key": key,
                "reasons": reasons, "source_pdf": f"Cancioneiro-E-BOOK-CONGRENAJE-2025.pdf#page={start_p}",
            })

    return write_report("congrenaje", items)


# ---------- 2. Scanned PDFs from webcrap2 & webcrap3 ----------

def process_scanned_pdfs() -> dict:
    targets: List[Tuple[str, Path, str]] = []
    # Collect empty_xml_needs_ocr entries from legado and wc3 reports
    for src in ("legado", "wc3"):
        rp = REPORTS_DIR / f"{src}_report.json"
        if not rp.exists():
            continue
        with open(rp, encoding="utf-8") as f:
            data = json.load(f)
        for it in data.get("items", []):
            if "empty_xml_needs_ocr" in it.get("reasons", []):
                pdf_p = ROOT / it["source_pdf"]
                if pdf_p.exists():
                    targets.append((src, pdf_p, it.get("title") or pdf_p.stem))

    items = []
    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        for src, pdf_p, title in targets:
            out_dir = OUT_DIR / src
            prefix = tmp / slugify(pdf_p.stem, 30)
            subprocess.run(
                ["pdftoppm", "-png", "-r", "300", "-l", "3", str(pdf_p), str(prefix)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            pngs = sorted(tmp.glob(f"{prefix.name}-*.png"))
            all_chords: List[str] = []
            all_confs: List[float] = []
            body: List[str] = []
            for pg_i, png in enumerate(pngs, 1):
                try:
                    proc = preprocess_score_image(png)
                    cleaned = suppress_staff_lines(proc)
                    words = run_tsv_ocr(cleaned, lang="por+eng+deu", psm=6)
                    ch, cf, bl = extract_chords_from_tsv(words)
                    all_chords.extend(ch)
                    all_confs.extend(cf)
                    body.extend(bl)
                except Exception:
                    continue

            if not all_chords:
                items.append({
                    "file": "", "title": title, "mode": f"ocr_scanned_{src}",
                    "score": 0.0, "chord_count": 0, "key": None,
                    "reasons": ["no_chords_detected_ocr"], "source_pdf": str(pdf_p.relative_to(ROOT)),
                })
                continue

            mean_conf = (sum(all_confs) / len(all_confs)) if all_confs else 0.0
            score = round(min(0.82, max(0.30, (mean_conf / 100.0) * 0.85)), 3)
            out_name = f"{src}-ocr-{slugify(pdf_p.stem, 45)}.cho"
            key = guess_key_from_chords(all_chords)
            metas = {"source": f"{src}_ocr", "pdf": pdf_p.name}
            cho_text = format_cho(title, "", key, metas, body, score)
            (out_dir / out_name).write_text(cho_text, encoding="utf-8")
            items.append({
                "file": out_name, "title": title, "mode": f"ocr_scanned_{src}",
                "score": score, "chord_count": len(all_chords), "key": key,
                "reasons": ["ocr_tesseract_tsv", f"ocr_mean_conf_{mean_conf:.0f}"],
                "source_pdf": str(pdf_p.relative_to(ROOT)),
            })

    return write_report("scanned_ocr", items)


def main():
    s1 = process_congrenaje()
    s2 = process_scanned_pdfs()
    print("\n=== ALL OCR SOURCES COMPLETE ===")
    print(json.dumps([s1, s2], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
