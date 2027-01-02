#!/usr/bin/env python3
"""Build static dataset (catalog.json, lyrics.json, SVGs, ChordPro files) for Livro de Canto da IECLB."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

# Ensure scripts/ is importable whether run as `python3 scripts/build_dataset.py` or module
SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_SCRIPTS = SCRIPTS_DIR.parent / ".agents" / "skills" / "chordpro-ocr-skill" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

from chord_extractor import extract_hymn_from_xml_pages, load_pdf_xml_cache
from chord_extractor.confidence_report import HymnConfidence, write_confidence_reports

REPO_ROOT = SCRIPTS_DIR.parent
DEFAULT_PDF = REPO_ROOT.parent / "Livro de Canto da IECLB - Harmonização a três vozes.pdf"
DEFAULT_LYRICS = REPO_ROOT.parent / "webcrap-livro-canto" / "output" / "lci-hinos.json"
DEFAULT_BASE_CATALOG = SCRIPTS_DIR / "base_catalog.json"

TOTAL_PDF_PAGES = 797


def make_hymn_id(lci_num: int, version: Any) -> str:
    if not version:
        return str(lci_num)
    m = re.search(r"(\d+)", str(version))
    suffix = m.group(1) if m else "2"
    return f"{lci_num}-{suffix}"


def make_file_slug(lci_num: int, version: Any) -> str:
    base = f"lci-{lci_num:03d}"
    if not version:
        return base
    m = re.search(r"(\d+)", str(version))
    suffix = m.group(1) if m else "2"
    return f"{base}-{suffix}"


def format_subtitle(authors: dict[str, str | None]) -> str:
    parts = []
    if authors.get("lyrics") and authors.get("music") and authors["lyrics"] == authors["music"]:
        parts.append(f"L e M: {authors['lyrics']}")
    else:
        if authors.get("lyrics"):
            parts.append(f"L: {authors['lyrics']}")
        if authors.get("music"):
            parts.append(f"M: {authors['music']}")
    if authors.get("translation"):
        parts.append(f"T: {authors['translation']}")
    if authors.get("arrangement"):
        parts.append(f"A: {authors['arrangement']}")
    return " | ".join(parts)


def is_manually_reviewed_cho(path: Path) -> bool:
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8", errors="ignore")
    return "{meta: status draft}" not in text


def main() -> int:
    parser = argparse.ArgumentParser(description="Build static dataset for Livro de Canto da IECLB")
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF, help="Path to source PDF")
    parser.add_argument("--lyrics", type=Path, default=DEFAULT_LYRICS, help="Path to scraped lci-hinos.json")
    parser.add_argument("--base-catalog", type=Path, default=DEFAULT_BASE_CATALOG, help="Path to base_catalog.json")
    parser.add_argument("--sample", type=int, default=0, help="Only process first N hymns (+ LCI 90 and 641)")
    parser.add_argument("--skip-svg", action="store_true", help="Skip pdf2svg conversion")
    parser.add_argument("--skip-chords", action="store_true", help="Skip ChordPro extraction")
    parser.add_argument("--force", action="store_true", help="Overwrite even manually edited .cho files")
    args = parser.parse_args()

    base_catalog: list[dict[str, Any]] = json.loads(args.base_catalog.read_text(encoding="utf-8"))
    scraped: dict[str, dict[str, Any]] = {}
    if args.lyrics.exists():
        scraped = json.loads(args.lyrics.read_text(encoding="utf-8"))
        print(f"Loaded {len(scraped)} hymns from {args.lyrics.name}")
    else:
        print(f"WARNING: lyrics file not found at {args.lyrics}", file=sys.stderr)

    data_dir = REPO_ROOT / "public" / "data"
    scores_dir = REPO_ROOT / "public" / "scores"
    chords_dir = REPO_ROOT / "public" / "chords"
    data_dir.mkdir(parents=True, exist_ok=True)
    scores_dir.mkdir(parents=True, exist_ok=True)
    chords_dir.mkdir(parents=True, exist_ok=True)

    total_hymns = len(base_catalog)
    if args.sample > 0:
        sample_indices = set(range(min(args.sample, total_hymns)))
        for idx, item in enumerate(base_catalog):
            if item["lci_num"] in (90, 641):
                sample_indices.add(idx)
        print(f"Pilot mode: processing {len(sample_indices)} hymns (catalog still includes all {total_hymns}).")
    else:
        sample_indices = set(range(total_hymns))

    # Load all PDF XML pages in a single fast pdftohtml pass when extracting chords
    xml_cache = {}
    if not args.skip_chords:
        if args.sample == 0:
            print(f"Parsing full PDF XML via pdftohtml ({TOTAL_PDF_PAGES} pages)...")
            xml_cache = load_pdf_xml_cache(args.pdf)
            print(f"Loaded {len(xml_cache)} XML pages.")

    catalog_hymns: list[dict[str, Any]] = []
    lyrics_out: dict[str, dict[str, Any]] = {}
    confidence_records: list[HymnConfidence] = []
    all_themes: set[str] = set()
    svg_count = 0
    svg_total_bytes = 0
    cho_written = 0
    cho_skipped_reviewed = 0

    for idx, item in enumerate(base_catalog):
        lci_num: int = item["lci_num"]
        raw_version = item.get("version")
        version: str | None = f"{raw_version}ª versão" if isinstance(raw_version, int) else raw_version
        start_page: int = item["orig_page"]
        end_page: int = (base_catalog[idx + 1]["orig_page"] - 1) if idx + 1 < total_hymns else TOTAL_PDF_PAGES
        page_numbers = list(range(start_page, end_page + 1))

        hymn_id = make_hymn_id(lci_num, version)
        slug = make_file_slug(lci_num, version)
        scrap_entry = scraped.get(str(lci_num), {})
        scrap_authors = scrap_entry.get("authors") or {}
        themes = [t.strip() for t in (scrap_entry.get("themes") or []) if t and t.strip()]
        all_themes.update(themes)

        title = item["name"]
        source_url = scrap_entry.get("sourceUrl")
        lyrics_text = scrap_entry.get("lyrics") or ""

        if str(lci_num) not in lyrics_out and lyrics_text:
            lyrics_out[str(lci_num)] = {
                "lyrics": lyrics_text,
                "sourceUrl": source_url,
            }

        authors = {
            "lyrics": scrap_authors.get("lyrics"),
            "music": scrap_authors.get("music"),
            "translation": scrap_authors.get("translation"),
            "arrangement": scrap_authors.get("arrangement"),
        }

        score_rel_paths: list[str] = []
        for p_idx, pdf_page in enumerate(page_numbers, start=1):
            rel = f"scores/{slug}-p{p_idx}.svg"
            score_rel_paths.append(rel)
            if idx in sample_indices and not args.skip_svg:
                out_svg = REPO_ROOT / "public" / rel
                subprocess.run(
                    ["pdf2svg", str(args.pdf), str(out_svg), str(pdf_page)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                )
                svg_count += 1
                svg_total_bytes += out_svg.stat().st_size

        chord_rel = f"chords/{slug}.cho"
        chord_path = REPO_ROOT / "public" / chord_rel
        detected_key: str | None = None
        chord_status = "missing"

        if idx in sample_indices and not args.skip_chords:
            if not xml_cache:
                page_map = load_pdf_xml_cache(args.pdf, first_page=start_page, last_page=end_page)
            else:
                page_map = xml_cache
            xml_pages = [(p, page_map[p]) for p in page_numbers if p in page_map]

            # Run extraction once to get arrangement & chords
            pre_subtitle = format_subtitle(authors)
            result = extract_hymn_from_xml_pages(
                xml_pages=xml_pages,
                hymn_id=hymn_id,
                lci_num=lci_num,
                version=version,
                title=title,
                subtitle=pre_subtitle,
                canonical_lyrics=lyrics_text,
            )
            if not authors["arrangement"] and result.arrangement:
                authors["arrangement"] = result.arrangement
                new_subtitle = format_subtitle(authors)
                if new_subtitle != pre_subtitle:
                    result = extract_hymn_from_xml_pages(
                        xml_pages=xml_pages,
                        hymn_id=hymn_id,
                        lci_num=lci_num,
                        version=version,
                        title=title,
                        subtitle=new_subtitle,
                        canonical_lyrics=lyrics_text,
                    )

            detected_key = result.key
            confidence_records.append(result.confidence)

            if not args.force and is_manually_reviewed_cho(chord_path):
                cho_skipped_reviewed += 1
                chord_status = "reviewed"
                m_key = re.search(r"\{key:\s*([^}]+)\}", chord_path.read_text(encoding="utf-8", errors="ignore"))
                if m_key:
                    detected_key = m_key.group(1).strip()
            else:
                chord_path.write_text(result.chordpro, encoding="utf-8")
                cho_written += 1
                chord_status = "draft"
        elif chord_path.exists():
            chord_status = "reviewed" if is_manually_reviewed_cho(chord_path) else "draft"
            m_key = re.search(r"\{key:\s*([^}]+)\}", chord_path.read_text(encoding="utf-8", errors="ignore"))
            if m_key:
                detected_key = m_key.group(1).strip()

        catalog_hymns.append(
            {
                "id": hymn_id,
                "lciNum": lci_num,
                "version": version,
                "title": title,
                "authors": authors,
                "themes": themes,
                "sourceUrl": source_url,
                "key": detected_key,
                "pageCount": len(page_numbers),
                "scores": score_rel_paths,
                "chordFile": chord_rel,
                "chordStatus": chord_status,
            }
        )

    catalog_payload = {
        "version": 1,
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "totalHymns": len(catalog_hymns),
        "themes": sorted(all_themes),
        "hymns": catalog_hymns,
    }

    (data_dir / "catalog.json").write_text(
        json.dumps(catalog_payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    (data_dir / "lyrics.json").write_text(
        json.dumps(lyrics_out, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    print(f"Wrote public/data/catalog.json ({len(catalog_hymns)} hymns, {len(all_themes)} themes)")
    print(f"Wrote public/data/lyrics.json ({len(lyrics_out)} lyrics)")
    if svg_count > 0:
        avg_kb = (svg_total_bytes / svg_count) / 1024
        proj_mb = (avg_kb * 795) / 1024
        print(
            f"Generated {svg_count} SVGs: {svg_total_bytes / (1024 * 1024):.2f} MB total "
            f"(avg {avg_kb:.1f} KB/page -> projected 795 pages: ~{proj_mb:.1f} MB)"
        )
    if cho_written or cho_skipped_reviewed:
        print(f"ChordPro files: {cho_written} written, {cho_skipped_reviewed} reviewed preserved")
    if confidence_records:
        summary = write_confidence_reports(
            confidence_records,
            json_path=data_dir / "chord_extraction_report.json",
            csv_path=SCRIPTS_DIR / "chord_extraction_report.csv",
        )
        print(
            f"Confidence report: high={summary['high']}, medium={summary['medium']}, low={summary['low']} | "
            f"all_stanzas_chorded={summary['all_stanzas_chorded']}/{summary['total']} "
            f"(incomplete={summary['incomplete_stanzas']}, no_chords_pdf={summary['no_chords_in_pdf']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
