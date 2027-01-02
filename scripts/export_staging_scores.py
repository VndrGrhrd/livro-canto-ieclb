#!/usr/bin/env python3
"""Export SVG (or PNG fallback for scanned/raster PDFs) score pages into output_staging/scores/.

Reads the staging reports in output_staging/reports/ so filenames match the .cho stems:
- legado:     output_staging/scores/legado/<stem>-p<N>.svg (or .png if scanned_ocr)
- wc3:        output_staging/scores/wc3/<stem>-p<N>.svg (or .png if scanned_ocr)
- ceg:        output_staging/scores/ceg/<stem>.svg (single vector page from cantando_em_grupos.pdf)
- congrenaje: output_staging/scores/congrenaje/<stem>-p<N>.png (raster 200 DPI scores inside CorelDRAW PDF)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
STAGING = ROOT / "livro-canto-ieclb/scripts/output_staging"
REPORTS = STAGING / "reports"
SCORES = STAGING / "scores"

for sub in ("legado", "wc3", "ceg", "congrenaje"):
    (SCORES / sub).mkdir(parents=True, exist_ok=True)


def pdf_page_count(pdf_path: Path) -> int:
    try:
        out = subprocess.check_output(["pdfinfo", str(pdf_path)], stderr=subprocess.DEVNULL).decode("utf-8", "ignore")
        m = re.search(r"^Pages:\s*(\d+)", out, re.M)
        return int(m.group(1)) if m else 1
    except Exception:
        return 1


def export_page_svg(pdf_path: Path, page_num: int, out_svg: Path) -> bool:
    if out_svg.exists() and out_svg.stat().st_size > 200:
        return True
    try:
        r = subprocess.run(
            ["pdf2svg", str(pdf_path), str(out_svg), str(page_num)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
        )
        if r.returncode == 0 and out_svg.exists() and out_svg.stat().st_size > 200:
            return True
    except Exception:
        pass
    # Fallback: pdftocairo -svg
    try:
        tmp_base = str(out_svg.with_suffix(""))
        r = subprocess.run(
            ["pdftocairo", "-svg", "-f", str(page_num), "-l", str(page_num), str(pdf_path), f"{tmp_base}.svg"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
        )
        return r.returncode == 0 and out_svg.exists() and out_svg.stat().st_size > 200
    except Exception:
        return False


def export_page_png(pdf_path: Path, page_num: int, out_png: Path, dpi: int = 180) -> bool:
    if out_png.exists() and out_png.stat().st_size > 500:
        return True
    try:
        prefix = out_png.with_suffix("")
        r = subprocess.run(
            ["pdftoppm", "-png", "-r", str(dpi), "-singlefile", "-f", str(page_num), "-l", str(page_num), str(pdf_path), str(prefix)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
        )
        return r.returncode == 0 and out_png.exists() and out_png.stat().st_size > 500
    except Exception:
        return False


def build_jobs() -> List[Tuple[str, str, Path, int, Path]]:
    """Return list of (source, fmt, pdf_path, page_num, out_path)."""
    jobs: List[Tuple[str, str, Path, int, Path]] = []

    # 1. legado & wc3 (digital PDFs -> SVG)
    for src in ("legado", "wc3"):
        rp = REPORTS / f"{src}_report.json"
        if not rp.exists():
            continue
        with open(rp, encoding="utf-8") as f:
            items = json.load(f).get("items", [])
        for it in items:
            cho_fn = it.get("file") or ""
            if not cho_fn:
                continue
            pdf_rel = it.get("source_pdf", "")
            pdf_p = ROOT / pdf_rel
            if not pdf_p.exists():
                continue
            stem = Path(cho_fn).stem
            n_pages = min(pdf_page_count(pdf_p), 6)  # cap at 6 pages per score
            for pg in range(1, n_pages + 1):
                out_p = SCORES / src / f"{stem}-p{pg}.svg"
                jobs.append((src, "svg", pdf_p, pg, out_p))

    # 2. scanned_ocr (raster PDFs -> PNG)
    rp_ocr = REPORTS / "scanned_ocr_report.json"
    if rp_ocr.exists():
        with open(rp_ocr, encoding="utf-8") as f:
            items = json.load(f).get("items", [])
        for it in items:
            cho_fn = it.get("file") or ""
            if not cho_fn:
                continue
            src = "wc3" if cho_fn.startswith("wc3-") else "legado"
            pdf_p = ROOT / it.get("source_pdf", "")
            if not pdf_p.exists():
                continue
            stem = Path(cho_fn).stem
            n_pages = min(pdf_page_count(pdf_p), 6)
            for pg in range(1, n_pages + 1):
                out_p = SCORES / src / f"{stem}-p{pg}.png"
                jobs.append((f"{src}_ocr", "png", pdf_p, pg, out_p))

    # 3. CEG (vector SVG per page from cantando_em_grupos.pdf)
    rp_ceg = REPORTS / "ceg_report.json"
    ceg_pdf = ROOT / "webcrap3-livro-canto/cantando_em_grupos.pdf"
    if rp_ceg.exists() and ceg_pdf.exists():
        with open(rp_ceg, encoding="utf-8") as f:
            items = json.load(f).get("items", [])
        for it in items:
            cho_fn = it.get("file") or ""
            if not cho_fn:
                continue
            m = re.search(r"#page=(\d+)$", it.get("source_pdf", ""))
            if not m:
                continue
            pg = int(m.group(1))
            stem = Path(cho_fn).stem
            out_p = SCORES / "ceg" / f"{stem}.svg"
            jobs.append(("ceg", "svg", ceg_pdf, pg, out_p))

    # 4. CONGRENAJE 2025 (embedded raster scores -> PNG 180 DPI)
    rp_cong = REPORTS / "congrenaje_report.json"
    cong_pdf = ROOT / "Cancioneiro-E-BOOK-CONGRENAJE-2025.pdf"
    if rp_cong.exists() and cong_pdf.exists():
        with open(rp_cong, encoding="utf-8") as f:
            items = json.load(f).get("items", [])
        entries_sorted = []
        for it in items:
            m = re.search(r"#page=(\d+)$", it.get("source_pdf", ""))
            if m:
                entries_sorted.append((int(m.group(1)), it))
        entries_sorted.sort(key=lambda x: x[0])
        for i, (start_p, it) in enumerate(entries_sorted):
            cho_fn = it.get("file") or ""
            if not cho_fn:
                continue
            end_p = entries_sorted[i + 1][0] - 1 if i + 1 < len(entries_sorted) else 107
            end_p = max(start_p, min(end_p, start_p + 2))
            stem = Path(cho_fn).stem
            for local_i, pg in enumerate(range(start_p, end_p + 1), 1):
                out_p = SCORES / "congrenaje" / f"{stem}-p{local_i}.png"
                jobs.append(("congrenaje", "png", cong_pdf, pg, out_p))

    return jobs


def run_job(job: Tuple[str, str, Path, int, Path]) -> Tuple[str, str, bool]:
    src, fmt, pdf_p, pg, out_p = job
    if fmt == "svg":
        ok = export_page_svg(pdf_p, pg, out_p)
        if not ok:
            # Fallback to PNG
            png_p = out_p.with_suffix(".png")
            ok_png = export_page_png(pdf_p, pg, png_p, dpi=180)
            return src, "png_fallback" if ok_png else "failed", ok_png
        return src, "svg", True
    else:
        ok = export_page_png(pdf_p, pg, out_p, dpi=180)
        return src, "png" if ok else "failed", ok


def main():
    jobs = build_jobs()
    print(f"Total score export jobs: {len(jobs)}")
    counts: Dict[str, Dict[str, int]] = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(run_job, j) for j in jobs]
        for fut in as_completed(futs):
            src, kind, _ = fut.result()
            counts.setdefault(src, {})
            counts[src][kind] = counts[src].get(kind, 0) + 1

    out_report = REPORTS / "scores_export_report.json"
    with open(out_report, "w", encoding="utf-8") as f:
        json.dump(counts, f, ensure_ascii=False, indent=2)
    print(json.dumps(counts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
