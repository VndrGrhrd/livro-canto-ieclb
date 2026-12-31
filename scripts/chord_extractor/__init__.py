"""High-level API for extracting ChordPro files from PDF + canonical lyrics JSON."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .chordpro_formatter import format_chordpro
from .confidence_report import HymnConfidence, evaluate_hymn_confidence
from .lyrics_reconciler import CanonicalSection, parse_canonical_lyrics, reconcile_sections
from .pdf_aligner import align_pages_to_sections, detect_key
from .pdf_parser import ParsedPage, parse_page, run_pdftohtml_xml
from .stanza_projector import project_missing_stanzas


@dataclass
class ExtractionResult:
    chordpro: str
    key: str | None
    arrangement: str | None
    confidence: HymnConfidence
    sections: list[CanonicalSection]


def extract_hymn_from_xml_pages(
    xml_pages: list[tuple[int, tuple[ET.Element, dict[str, tuple[str, int]]]]],
    hymn_id: str,
    lci_num: int,
    version: str | None,
    title: str,
    subtitle: str,
    canonical_lyrics: str,
) -> ExtractionResult:
    """Run the full extraction pipeline for a single hymn given its parsed XML pages."""
    parsed_pages: list[ParsedPage] = [
        parse_page(page_el, page_num=pnum, is_first_page=(idx == 0), fontspecs=fspecs)
        for idx, (pnum, (page_el, fspecs)) in enumerate(xml_pages)
    ]
    arrangement = next((p.arrangement for p in parsed_pages if p.arrangement), None)
    pdf_sections, all_chords = align_pages_to_sections(parsed_pages)
    detected_key = detect_key(all_chords)

    canon_sections = parse_canonical_lyrics(canonical_lyrics)
    reconcile_sections(pdf_sections, canon_sections)
    project_missing_stanzas(canon_sections)

    chordpro_text = format_chordpro(
        lci_num=lci_num,
        title=title,
        subtitle=subtitle,
        key=detected_key,
        sections=canon_sections,
        fallback_lyrics=canonical_lyrics,
    )

    page_nums = [pnum for pnum, _ in xml_pages]
    conf = evaluate_hymn_confidence(
        hymn_id=hymn_id,
        lci_num=lci_num,
        version=version,
        title=title,
        pages=page_nums,
        key=detected_key,
        total_chords_pdf=len(all_chords),
        sections=canon_sections,
    )
    return ExtractionResult(
        chordpro=chordpro_text,
        key=detected_key,
        arrangement=arrangement,
        confidence=conf,
        sections=canon_sections,
    )


def load_pdf_xml_cache(pdf_path: Path, first_page: int | None = None, last_page: int | None = None) -> dict[int, ET.Element]:
    """Parse PDF pages once via `pdftohtml -xml` and return a page_num -> Element dict."""
    return run_pdftohtml_xml(pdf_path, first_page=first_page, last_page=last_page)
