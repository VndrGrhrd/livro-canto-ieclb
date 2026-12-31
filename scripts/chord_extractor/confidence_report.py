"""Confidence scoring and report generation (JSON + CSV) for all extracted hymns."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .lyrics_reconciler import CanonicalSection


@dataclass
class HymnConfidence:
    hymn_id: str
    lci_num: int
    version: str | None
    title: str
    pages: list[int]
    key: str | None
    confidence: str  # "high" | "medium" | "low"
    score: float
    all_stanzas_chorded: bool
    uncifred_stanzas: list[str] = field(default_factory=list)
    total_chords_pdf: int = 0
    stanzas_total: int = 0
    stanzas_pdf: int = 0
    stanzas_projected: int = 0
    avg_similarity: float = 0.0
    reasons: list[str] = field(default_factory=list)


def evaluate_hymn_confidence(
    hymn_id: str,
    lci_num: int,
    version: str | None,
    title: str,
    pages: list[int],
    key: str | None,
    total_chords_pdf: int,
    sections: list[CanonicalSection],
) -> HymnConfidence:
    """Compute confidence level, score, and explicit uncifred stanza tracking."""
    reasons: list[str] = []
    uncifred: list[str] = []
    real_sections = [s for s in sections if s.lines]

    stanzas_pdf = 0
    stanzas_projected = 0
    sims: list[float] = []

    for idx, sec in enumerate(real_sections):
        has_chords = any(bool(pl) for pl in sec.chords_per_line)
        sec_label = (
            f"Refrão" if sec.kind == "chorus"
            else (f"Estrofe {sec.stanza_num}" if sec.stanza_num is not None else f"Bloco {idx + 1}")
        )
        if not has_chords:
            uncifred.append(sec_label)
        if sec.source == "pdf":
            stanzas_pdf += 1
            sims.append(sec.similarity)
        elif sec.source == "projected":
            stanzas_projected += 1
            sims.append(sec.similarity)
        elif sec.source == "chorus_copy":
            stanzas_pdf += 1
            sims.append(1.0)

    if total_chords_pdf == 0:
        reasons.append("no_chords_in_pdf")
    if uncifred:
        reasons.append(f"incomplete_stanza_coverage:{','.join(uncifred)}")
    if stanzas_projected > 0:
        proj_nums = [
            str(s.stanza_num or (i + 1))
            for i, s in enumerate(real_sections)
            if s.source == "projected"
        ]
        reasons.append(f"stanzas_projected:{','.join(proj_nums)}")

    avg_sim = round(sum(sims) / len(sims), 3) if sims else 0.0
    if sims and avg_sim < 0.70:
        reasons.append(f"low_text_similarity:{avg_sim}")

    all_chorded = len(uncifred) == 0 and len(real_sections) > 0

    # Compute overall score
    if total_chords_pdf == 0 or not real_sections:
        score = 0.0
        level = "low"
    else:
        coverage = (len(real_sections) - len(uncifred)) / len(real_sections)
        score = round(0.55 * coverage + 0.45 * avg_sim, 3)
        if not all_chorded or score < 0.72:
            level = "low"
        elif stanzas_projected > 0 or score < 0.88:
            level = "medium"
        else:
            level = "high"

    return HymnConfidence(
        hymn_id=hymn_id,
        lci_num=lci_num,
        version=version,
        title=title,
        pages=pages,
        key=key,
        confidence=level,
        score=score,
        all_stanzas_chorded=all_chorded,
        uncifred_stanzas=uncifred,
        total_chords_pdf=total_chords_pdf,
        stanzas_total=len(real_sections),
        stanzas_pdf=stanzas_pdf,
        stanzas_projected=stanzas_projected,
        avg_similarity=avg_sim,
        reasons=reasons,
    )


def write_confidence_reports(
    records: list[HymnConfidence],
    json_path: Path,
    csv_path: Path,
) -> dict[str, Any]:
    """Write JSON and CSV confidence reports and return summary stats."""
    summary = {
        "total": len(records),
        "high": sum(1 for r in records if r.confidence == "high"),
        "medium": sum(1 for r in records if r.confidence == "medium"),
        "low": sum(1 for r in records if r.confidence == "low"),
        "all_stanzas_chorded": sum(1 for r in records if r.all_stanzas_chorded),
        "incomplete_stanzas": sum(1 for r in records if not r.all_stanzas_chorded),
        "no_chords_in_pdf": sum(1 for r in records if r.total_chords_pdf == 0),
    }
    payload = {
        "summary": summary,
        "hymns": [asdict(r) for r in records],
    }
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "hymn_id", "lci_num", "title", "pages", "key", "confidence", "score",
            "all_stanzas_chorded", "uncifred_stanzas", "total_chords_pdf",
            "stanzas_total", "stanzas_pdf", "stanzas_projected", "avg_similarity", "reasons",
        ])
        for r in records:
            writer.writerow([
                r.hymn_id,
                r.lci_num,
                r.title,
                "-".join(str(p) for p in r.pages),
                r.key or "",
                r.confidence,
                r.score,
                r.all_stanzas_chorded,
                "; ".join(r.uncifred_stanzas),
                r.total_chords_pdf,
                r.stanzas_total,
                r.stanzas_pdf,
                r.stanzas_projected,
                r.avg_similarity,
                " | ".join(r.reasons),
            ])
    return summary
