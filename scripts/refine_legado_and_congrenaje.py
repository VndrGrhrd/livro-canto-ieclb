#!/usr/bin/env python3
"""Refine `legado` and `congrenaje` staging .cho files using the upgraded stanza_projector.

- `legado`: reconciles extracted chords onto the canonical lyrics in `legado-hinos.json`
  and projects missing stanzas (always flagging `{meta: stanzas_projected ...}`).
- `congrenaje`: extracts the clean ordered chord sequence from the OCR lines, discards
  the OCR clef/notehead garbage text, maps chords proportionally onto the clean digital
  lyrics block, and projects onto extra stanzas (keeping `{meta: status draft}` since OCR).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
SCRIPTS_DIR = ROOT / "livro-canto-ieclb/scripts"
SKILL_SCRIPTS = ROOT / "livro-canto-ieclb/.agents/skills/chordpro-ocr-skill/scripts"
sys.path.insert(0, str(SKILL_SCRIPTS))

from chord_extractor.lyrics_reconciler import CanonicalSection, insert_chords_into_line  # type: ignore
from chord_extractor.stanza_projector import _syllabify_clean_mapped, project_missing_stanzas  # type: ignore

STAGING = SCRIPTS_DIR / "output_staging"
REPORTS = STAGING / "reports"
CHORD_TAG_RE = re.compile(r"\[([^\]]+)\]")
CONG_REF_MARKER = "{comment: Letra completa (texto digital original)}"


def extract_chords_from_body(body: str) -> list[str]:
    return [m.group(1) for m in CHORD_TAG_RE.finditer(body)]


def parse_canonical_lyrics(text: str) -> list[CanonicalSection]:
    sections: list[CanonicalSection] = []
    cur_kind = "verse"
    cur_num = 0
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

    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        if re.match(r"^(?:T|L|M|L\s*e\s*M|Letra|Música|Trad|Port\.|Arr\.)\s*:", s, re.I):
            continue
        if re.match(r"^\(?(estribilho|refr[aã]o|coro|estr\.?)\)?[:\s]*$", s, re.I):
            flush()
            cur_kind = "chorus"
            cur_num = 0
            continue
        m_num = re.match(r"^(\d+)\.\s*(.+)$", s)
        if m_num:
            flush()
            cur_kind = "verse"
            cur_num = int(m_num.group(1))
            cur_lines.append(s)
            continue
        # Remove short ALL-CAPS headers
        if s.isupper() and len(s.split()) <= 4 and not re.match(r"^\d+\.", s):
            continue
        cur_lines.append(s)

    flush()
    return sections


def distribute_chords_on_stanza(sec: CanonicalSection, chords: list[str]) -> bool:
    """Distribute an ordered chord list proportionally across `sec`'s metric syllables."""
    spans = []
    for li, ln in enumerate(sec.lines):
        sp, _ = _syllabify_clean_mapped(ln)
        for _syl, orig_s, _orig_e in sp:
            spans.append((li, orig_s))
    if not spans or not chords:
        return False

    n_sp = len(spans)
    n_ch = len(chords)
    ch_per_line: list[list[tuple[int, str]]] = [[] for _ in sec.lines]
    prev_idx = -1
    for i, ch in enumerate(chords):
        if n_ch == 1:
            t_idx = 0
        else:
            t_idx = int(round((i / (n_ch - 1)) * (n_sp - 1)))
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


def refine_legado() -> dict:
    with open(ROOT / "webcrap2-livro-canto/output/legado-hinos.json", encoding="utf-8") as f:
        legado_json = json.load(f)
    with open(REPORTS / "legado_report.json", encoding="utf-8") as f:
        legado_rep = json.load(f)

    out_dir = STAGING / "legado"
    results = []
    for it in legado_rep.get("items", []):
        fn = it.get("file") or ""
        if not fn:
            continue
        # Only refine draft non-tipo-a files (tipo-a letra-cifrada already has exact alignment!)
        if it.get("mode") == "tipo_a_letra_cifrada":
            continue
        cho_path = out_dir / fn
        if not cho_path.exists():
            continue

        # Find slug from source_pdf: webcrap2-livro-canto/output/pdfs/<slug>/<file>.pdf
        parts_p = Path(it.get("source_pdf", "")).parts
        if "pdfs" not in parts_p:
            continue
        slug = parts_p[parts_p.index("pdfs") + 1]
        meta = legado_json.get(slug)
        if not meta or not meta.get("lyrics"):
            continue

        text = cho_path.read_text(encoding="utf-8")
        if "\n\n" not in text:
            continue
        header, body = text.split("\n\n", 1)
        chords = extract_chords_from_body(body)
        if len(chords) < 3:
            continue

        sections = parse_canonical_lyrics(meta["lyrics"])
        if not sections:
            continue
        v1 = next((s for s in sections if s.kind == "verse" and s.stanza_num == 1), sections[0])
        if len(" ".join(v1.lines)) < 20:
            continue

        # Use at most 1 stanza worth of chords (capped reasonably to avoid cramming)
        per_stanza_cap = min(len(chords), max(6, len(chords) // max(1, min(len(sections), 2))))
        if not distribute_chords_on_stanza(v1, chords[:per_stanza_cap]):
            continue
        proj_idxs = project_missing_stanzas(sections)

        new_blocks = []
        proj_nums = []
        sims = []
        for idx, sec in enumerate(sections):
            if sec.kind == "chorus":
                new_blocks.append("{comment: Refrão}\n" + "\n".join(sec.chorded_lines))
            else:
                new_blocks.append("\n".join(sec.chorded_lines))
            if idx in proj_idxs:
                proj_nums.append(str(sec.stanza_num or (idx + 1)))
                sims.append(sec.similarity)

        mean_sim = round(sum(sims) / len(sims), 3) if sims else 0.85
        h_lines = [
            ln for ln in header.splitlines()
            if not ln.startswith("{meta: stanzas_projected")
            and not ln.startswith("{meta: projection_confidence")
            and not ln.startswith("{meta: refined_from_canonical")
        ]
        h_lines.append("{meta: refined_from_canonical true}")
        if proj_nums:
            h_lines.append(f"{{meta: stanzas_projected {','.join(proj_nums)}}}")
        h_lines.append(f"{{meta: projection_confidence {mean_sim:.3f}}}")

        cho_path.write_text("\n".join(h_lines) + "\n\n" + "\n\n".join(new_blocks) + "\n", encoding="utf-8")
        results.append({
            "file": fn,
            "stanzas_total": len(sections),
            "stanzas_projected": proj_nums,
            "projection_confidence": mean_sim,
            "chords_used": per_stanza_cap,
        })

    rep_p = REPORTS / "legado_projection_report.json"
    with open(rep_p, "w", encoding="utf-8") as f:
        json.dump({
            "total_refined": len(results),
            "high_proj_conf_ge_90": sum(1 for r in results if r["projection_confidence"] >= 0.90),
            "items": results,
        }, f, ensure_ascii=False, indent=2)
    print(f"[legado] refined {len(results)} files ({sum(1 for r in results if r['projection_confidence'] >= 0.90)} proj_conf >= 0.90)")
    return {"legado_refined": len(results)}


def refine_congrenaje() -> dict:
    out_dir = STAGING / "congrenaje"
    results = []
    for cho_path in sorted(out_dir.glob("*.cho")):
        text = cho_path.read_text(encoding="utf-8")
        if CONG_REF_MARKER not in text or "\n\n" not in text:
            continue
        header, body = text.split("\n\n", 1)
        ocr_raw, dig_raw = body.split(CONG_REF_MARKER, 1)
        chords = extract_chords_from_body(ocr_raw)
        if not chords:
            continue

        sections = parse_canonical_lyrics(dig_raw)
        if not sections:
            continue
        v1 = next((s for s in sections if s.kind == "verse" and s.stanza_num == 1), sections[0])
        if len(" ".join(v1.lines)) < 15:
            continue

        if not distribute_chords_on_stanza(v1, chords):
            continue
        proj_idxs = project_missing_stanzas(sections)

        new_blocks = []
        proj_nums = []
        sims = []
        for idx, sec in enumerate(sections):
            if sec.kind == "chorus":
                new_blocks.append("{comment: Refrão}\n" + "\n".join(sec.chorded_lines))
            else:
                new_blocks.append("\n".join(sec.chorded_lines))
            if idx in proj_idxs:
                proj_nums.append(str(sec.stanza_num or (idx + 1)))
                sims.append(sec.similarity)

        mean_sim = round(sum(sims) / len(sims), 3) if sims else 0.78
        h_lines = [
            ln for ln in header.splitlines()
            if not ln.startswith("{meta: stanzas_projected")
            and not ln.startswith("{meta: projection_confidence")
            and not ln.startswith("{meta: ocr_cleaned")
        ]
        h_lines.append("{meta: ocr_cleaned true}")
        if proj_nums:
            h_lines.append(f"{{meta: stanzas_projected {','.join(proj_nums)}}}")
        h_lines.append(f"{{meta: projection_confidence {mean_sim:.3f}}}")

        cho_path.write_text("\n".join(h_lines) + "\n\n" + "\n\n".join(new_blocks) + "\n", encoding="utf-8")
        results.append({
            "file": cho_path.name,
            "stanzas_total": len(sections),
            "stanzas_projected": proj_nums,
            "projection_confidence": mean_sim,
            "chords_used": len(chords),
        })

    rep_p = REPORTS / "congrenaje_projection_report.json"
    with open(rep_p, "w", encoding="utf-8") as f:
        json.dump({
            "total_refined": len(results),
            "high_proj_conf_ge_90": sum(1 for r in results if r["projection_confidence"] >= 0.90),
            "items": results,
        }, f, ensure_ascii=False, indent=2)
    print(f"[congrenaje] refined {len(results)} files ({sum(1 for r in results if r['projection_confidence'] >= 0.90)} proj_conf >= 0.90)")
    return {"congrenaje_refined": len(results)}


def main():
    r1 = refine_legado()
    r2 = refine_congrenaje()
    print(json.dumps({**r1, **r2}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
