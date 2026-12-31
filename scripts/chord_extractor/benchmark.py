"""Gold-standard benchmark comparing extracted .cho files against the 26 LCI hymns from the user's .docx."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import extract_hymn_from_xml_pages, load_pdf_xml_cache

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_PDF = REPO_ROOT.parent / "Livro de Canto da IECLB - Harmonização a três vozes.pdf"
DEFAULT_LYRICS = REPO_ROOT.parent / "webcrap-livro-canto" / "output" / "lci-hinos.json"
DEFAULT_CATALOG = REPO_ROOT / "scripts" / "base_catalog.json"

# Ground-truth chord sequences & stanza counts transcribed from the user's 23-page .docx (26 LCI hymns)
# Format: lci_num -> {"stanzas": expected_chorded_stanzas, "chords_stanza1": [...], "chords_chorus": [...]}
DOCX_BENCHMARK: dict[int, dict] = {
    6: {
        "stanzas": 6,
        "chords_stanza1": ["G", "C", "D", "G", "C", "G", "D", "G"],
    },
    25: {
        "stanzas": 3,
        "chords_stanza1": ["A", "D", "E7", "A", "A", "D", "E7", "A", "C#7", "F#m", "C#7", "F#m", "D", "A", "E7", "A"],
    },
    149: {
        "stanzas": 1,
        "chords_stanza1": ["D", "A", "Em", "A7", "D", "A", "G", "D", "A", "D"],
    },
    152: {
        "stanzas": 4,  # 1 chorus + 3 verses
        "chords_chorus": ["D", "F#m", "G", "D", "A7", "D", "F#m", "G", "A7", "D"],
        "chords_stanza1": ["D", "G", "A7", "D", "Bm", "Em", "A7", "D"],
    },
    155: {
        "stanzas": 4,
        "chords_chorus": ["Em", "Am", "B7", "Em"],
    },
    160: {
        "stanzas": 1,
        "chords_stanza1": ["D", "G/D", "D", "Em", "A", "D", "G/D", "D", "D7", "G", "D/F#", "Bm7", "Em", "A", "D"],
    },
    171: {
        "stanzas": 3,  # chorus + 2 verses
        "chords_chorus": ["C", "G7", "F", "C", "C7", "F", "G", "C"],
        "chords_stanza1": ["Am", "Em", "F", "C", "Am", "F", "G", "C"],
    },
    187: {
        "stanzas": 1,
        "chords_stanza1": ["D", "A7", "D", "Bm", "Em", "A7", "D"],
    },
    188: {
        "stanzas": 1,
        "chords_stanza1": ["G", "D", "Em", "G", "Am", "D", "G", "B7", "Em", "Am", "Dsus4", "D", "G"],
    },
    192: {
        "stanzas": 3,
        "chords_stanza1": ["C", "C7", "F", "Dm", "D7", "G", "F", "G", "Am/G", "Dm", "G/F", "C7"],
    },
    202: {
        "stanzas": 1,
        "chords_stanza1": ["D", "E", "A", "F#m", "Bm", "E", "A", "D", "C#7", "F#m", "Ddim", "A/E", "E7", "A"],
    },
    205: {
        "stanzas": 1,
        "chords_stanza1": ["A", "Bm", "E7", "A", "F#m", "C#m", "D", "A/C#", "D", "E7"],
    },
    206: {
        "stanzas": 4,  # chorus + 3 verses
        "chords_chorus": ["C", "Dm", "G7", "C", "Am", "Dm", "G7", "C"],
        "chords_stanza1": ["Cm", "G", "Bb", "G", "Cm", "C7", "Fm", "G", "C"],
    },
    208: {
        "stanzas": 1,
        "chords_stanza1": ["D", "Em", "A", "D", "Bm", "Em", "A", "D", "D", "G", "D", "E7", "A", "D", "Em", "A", "D"],
    },
    237: {
        "stanzas": 1,
        "chords_stanza1": ["C", "C/B", "Am", "F", "G", "C", "C7", "G", "C", "Am", "F", "F/G", "C"],
    },
    250: {
        "stanzas": 1,
        "chords_stanza1": ["G", "Am", "Dm", "G7", "C"],
    },
    286: {
        "stanzas": 1,
        "chords_stanza1": ["F", "C7", "F", "C7", "F"],
    },
    301: {
        "stanzas": 2,  # verse + chorus
        "chords_stanza1": ["E", "C#m", "A", "A/B", "E", "E", "C#m", "A", "A/B", "E"],
    },
    462: {
        "stanzas": 4,  # chorus + 3 verses
        "chords_stanza1": ["F", "Bb", "F", "C", "F", "F", "Bb", "F", "Dm", "Gm", "C", "F"],
    },
    472: {
        "stanzas": 5,
        "chords_stanza1": ["G", "Em", "Am", "D", "G", "Em", "C", "D", "G", "G7", "C", "G/D", "Dsus4", "D", "G"],
    },
    477: {
        "stanzas": 3,
        "chords_stanza1": ["C", "Dm", "G9", "C9", "Am", "C", "F", "Gsus4", "Am", "F", "G", "C"],
    },
    478: {
        "stanzas": 1,
        "chords_stanza1": ["C", "F", "C", "G", "C", "F", "C", "G7", "C", "F", "C", "G7", "C"],
    },
    537: {
        "stanzas": 2,
        "chords_stanza1": ["C", "Dm", "G7", "C", "G", "C", "Dm", "G7", "C"],
    },
    567: {
        "stanzas": 2,
        "chords_stanza1": ["C", "Dm", "G", "C", "C", "C7", "F", "Fm", "C/E", "G", "C"],
    },
    571: {
        "stanzas": 2,
        "chords_stanza1": ["G", "D", "D", "G", "G7", "G7", "C", "G", "Em", "Am", "D", "G", "G7"],
    },
    581: {
        "stanzas": 5,  # 4 verses + chorus
        "chords_stanza1": ["C", "F", "C", "F", "Dm", "G", "C"],
        "chords_chorus": ["Dm", "G", "C", "Am", "Dm", "G", "C"],
    },
    626: {
        "stanzas": 5,  # 4 verses + chorus
        "chords_stanza1": ["C", "Dm", "G7", "C", "Dm", "G7", "C", "G7", "C"],
        "chords_chorus": ["C", "Dm", "G7", "C", "C", "F", "G7", "C", "C", "F", "G7", "C"],
    },
}


def _norm_chord(c: str) -> str:
    return re.sub(r"[^A-Za-z0-9#b/]", "", c).replace("4", "sus4") if re.fullmatch(r"[A-G][#b]?4", c) else c


def _multiset_f1(pred: list[str], gold: list[str]) -> float:
    if not gold and not pred:
        return 1.0
    if not gold or not pred:
        return 0.0
    cp = Counter(_norm_chord(x) for x in pred)
    cg = Counter(_norm_chord(x) for x in gold)
    inter = sum((cp & cg).values())
    prec = inter / len(pred)
    rec = inter / len(gold)
    return (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0


def run_benchmark() -> int:
    base_catalog = json.loads(DEFAULT_CATALOG.read_text(encoding="utf-8"))
    scraped = json.loads(DEFAULT_LYRICS.read_text(encoding="utf-8"))

    by_lci: dict[int, tuple[int, int, str]] = {}
    for idx, item in enumerate(base_catalog):
        lci = item["lci_num"]
        if lci in DOCX_BENCHMARK and lci not in by_lci:
            sp = item["orig_page"]
            ep = base_catalog[idx + 1]["orig_page"] - 1 if idx + 1 < len(base_catalog) else 797
            by_lci[lci] = (sp, ep, item["name"])

    f1_scores: list[float] = []
    full_cov = 0

    print(f"Running benchmark on {len(by_lci)} LCI reference hymns from .docx...\n")
    print(f"{'LCI':>4} | {'Conf':>6} | {'AllStz':>6} | {'Stz':>5} | {'F1':>6} | Notes")
    print("-" * 78)

    for lci in sorted(by_lci):
        sp, ep, title = by_lci[lci]
        xml_map = load_pdf_xml_cache(DEFAULT_PDF, first_page=sp, last_page=ep)
        xml_pages = [(p, xml_map[p]) for p in range(sp, ep + 1) if p in xml_map]
        lyrics = scraped.get(str(lci), {}).get("lyrics", "")
        res = extract_hymn_from_xml_pages(
            xml_pages=xml_pages,
            hymn_id=str(lci),
            lci_num=lci,
            version=None,
            title=title,
            subtitle="",
            canonical_lyrics=lyrics,
        )

        gold = DOCX_BENCHMARK[lci]
        extracted_chords = re.findall(r"\[([^\]]+)\]", res.chordpro)
        # Compare unique section chord sequences (first verse / chorus)
        best_f1 = 0.0
        for sec in res.sections:
            sec_chords = [ch for line_pl in sec.chords_per_line for _, ch in line_pl]
            for g_key in ("chords_stanza1", "chords_chorus"):
                if g_key in gold:
                    best_f1 = max(best_f1, _multiset_f1(sec_chords, gold[g_key]))
        # Also compute combined F1 if gold has only chords_stanza1 and hymn has 1 section
        if len(res.sections) == 1 and "chords_stanza1" in gold:
            best_f1 = _multiset_f1(extracted_chords, gold["chords_stanza1"])

        f1_scores.append(best_f1)
        if res.confidence.all_stanzas_chorded:
            full_cov += 1

        note = ", ".join(res.confidence.reasons) if res.confidence.reasons else "ok"
        print(
            f"{lci:>4} | {res.confidence.confidence:>6} | "
            f"{str(res.confidence.all_stanzas_chorded):>6} | "
            f"{res.confidence.stanzas_pdf}+{res.confidence.stanzas_projected}/{res.confidence.stanzas_total} | "
            f"{best_f1:>6.3f} | {note}"
        )

    avg_f1 = sum(f1_scores) / max(1, len(f1_scores))
    print("-" * 78)
    print(f"Average F1: {avg_f1:.3f} | All stanzas chorded: {full_cov}/{len(by_lci)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_benchmark())
