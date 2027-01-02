#!/usr/bin/env python3
"""Step 1 — Refined CEG extractor + projector.

Key fixes from visual audit:
1. NEVER overwrites files marked `{meta: status reviewed}`.
2. Keeps exact `pdftohtml -xml` chord→syllable alignment on stanza 1 (the score lines under
   each staff) instead of redistributing chords proportionally across stanza 1.
3. Fixes final-stanza cutoff bug: collects ALL top-block reference lyrics lines strictly
   above the first staff (not stopping at `first_chord_top - 40` which could cut the last
   line of stanza 6 right above the first chord!).
4. Projects chords onto extra stanzas (2, 3, 4...) ONLY using the upgraded `stanza_projector`,
   preserving `//:` / `://` / `(2x)` and exact reference verse text.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
SCRIPTS_DIR = ROOT / "livro-canto-ieclb/scripts"
SKILL_SCRIPTS = ROOT / "livro-canto-ieclb/.agents/skills/chordpro-ocr-skill/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SKILL_SCRIPTS))

import extract_staging_digital as esd  # type: ignore
from chord_extractor.lyrics_reconciler import CanonicalSection, insert_chords_into_line  # type: ignore
from chord_extractor.stanza_projector import project_missing_stanzas  # type: ignore

STAGING_CEG = SCRIPTS_DIR / "output_staging/ceg"
REPORTS = SCRIPTS_DIR / "output_staging/reports"
CHORD_TAG_RE = re.compile(r"\[([^\]]+)\]")


def is_reviewed(cho_path: Path) -> bool:
    if not cho_path.exists():
        return False
    txt = cho_path.read_text(encoding="utf-8", errors="ignore")
    return "{meta: status reviewed}" in txt


def extract_chord_positions(line: str) -> tuple[str, list[tuple[int, str]]]:
    plain, placements = [], []
    pos, cursor = 0, 0
    for m in CHORD_TAG_RE.finditer(line):
        chunk = line[cursor:m.start()]
        plain.append(chunk)
        pos += len(chunk)
        placements.append((pos, m.group(1)))
        cursor = m.end()
    plain.append(line[cursor:])
    return "".join(plain), placements


def parse_ref_stanzas(ref_lines: list[str], title: str) -> list[CanonicalSection]:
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

    for ln in ref_lines:
        s = re.sub(r"\s+(?:LCI|HPD(?:\s+I+)?|CS\s+I+)\s+\d+\s*$", "", ln.strip()).strip()
        if not s or s.upper() == title.upper() or re.fullmatch(r"\d+", s):
            continue
        if s.isupper() and len(s.split()) <= 4 and not re.match(r"^\d+\.", s):
            continue
        if re.match(r"^\(?(estribilho|refr[aã]o|coro|estr\.?)\)?$", s, re.I):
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
    return sections


def main():
    with open(SCRIPTS_DIR / "output_staging/cross_index.json", encoding="utf-8") as f:
        cross = json.load(f)
    ceg_pdf = ROOT / "webcrap3-livro-canto/cantando_em_grupos.pdf"

    by_pdf_page: dict[int, list[dict]] = {}
    for e in cross.get("ceg", []):
        by_pdf_page.setdefault(e["pdfPage"], []).append(e)

    updated = 0
    skipped_reviewed = 0
    projected_count = 0
    items = []

    for pdf_p in range(5, 118):
        printed_p = pdf_p - 2
        entries = by_pdf_page.get(pdf_p, [])
        if entries:
            title = " / ".join(e["title"] for e in entries)
            lci_nums = sorted({ln for e in entries for ln in e.get("lciNums", [])})
            hpd_nums = sorted({hn for e in entries for hn in e.get("hpdNums", [])})
            cs_refs = sorted({cr for e in entries for cr in e.get("csRefs", [])})
        else:
            title = f"CEG p.{printed_p}"
            lci_nums, hpd_nums, cs_refs = [], [], []

        out_name = f"ceg-p{printed_p:03d}-{esd.slugify(title, 40)}.cho"
        out_path = STAGING_CEG / out_name
        if is_reviewed(out_path):
            skipped_reviewed += 1
            items.append({"file": out_name, "title": title, "status": "reviewed_preserved"})
            continue

        nodes, dims = esd.parse_pdf_xml(ceg_pdf, first_page=pdf_p, last_page=pdf_p)
        if not nodes:
            continue

        # 1. Exact chord→syllable extraction from staff (OpusChords)
        score_lines, chords, score, reasons = esd.extract_tipo_b_partitura(nodes, dims, prefer_opus_chords=True)
        if not chords:
            continue

        # 2. Extract FULL clean lyrics block strictly above the first chord node (smaller margin: -12px, NOT -40px!)
        chord_tops = [n.top for n in nodes if esd.is_chord_font(n.family)]
        first_chord_top = min(chord_tops) if chord_tops else 9999
        top_lyrics_nodes = [
            n for n in nodes
            if not esd.is_music_font(n.family) and not esd.is_chord_font(n.family)
            and not esd.is_pua_text(n.text)
            and 55 <= n.top < first_chord_top - 12
        ]
        top_rows = esd.group_rows(top_lyrics_nodes, y_tol=6)
        ref_lines = []
        for tr in top_rows:
            lt = " ".join(x.text.strip() for x in tr).strip()
            if re.match(r"^(LCI|HPD|CS\s+I)\s+\d+$", lt) or lt == title or re.fullmatch(r"\d+", lt):
                continue
            if len(lt) > 3:
                ref_lines.append(lt)

        # Build template section directly from exact XML score_lines (keeping exact placements!)
        tmpl_lines_plain = []
        tmpl_chords: list[list[tuple[int, str]]] = []
        for sl in score_lines:
            pl, chs = extract_chord_positions(sl)
            if pl.strip():
                tmpl_lines_plain.append(pl)
                tmpl_chords.append(chs)

        body_blocks = ["\n".join(score_lines)]
        proj_nums = []
        mean_proj_sim = None

        if ref_lines and tmpl_lines_plain:
            ref_secs = parse_ref_stanzas(ref_lines, title)
            # Only project onto stanzas 2+ (stanza 1 is kept exact from XML above!)
            extra_secs = [s for s in ref_secs if not (s.kind == "verse" and s.stanza_num == 1)]
            if extra_secs:
                tmpl_sec = CanonicalSection(
                    kind="verse",
                    stanza_num=1,
                    label="1.",
                    lines=tmpl_lines_plain,
                    chords_per_line=tmpl_chords,
                    chorded_lines=list(score_lines),
                    source="pdf",
                    similarity=1.0,
                )
                combined = [tmpl_sec] + extra_secs
                proj_idxs = project_missing_stanzas(combined)
                if proj_idxs:
                    projected_count += 1
                    sims = []
                    for idx in proj_idxs:
                        sec = combined[idx]
                        proj_nums.append(str(sec.stanza_num or idx))
                        sims.append(sec.similarity)
                        if sec.kind == "chorus":
                            body_blocks.append("{comment: Refrão}\n" + "\n".join(sec.chorded_lines))
                        else:
                            body_blocks.append("\n".join(sec.chorded_lines))
                    mean_proj_sim = round(sum(sims) / len(sims), 3) if sims else 0.0

        # Keep clean full reference if extra stanzas couldn't be parsed
        if ref_lines and not proj_nums:
            body_blocks.append("{comment: Letra completa (referência)}\n" + "\n".join(ref_lines))

        key = esd.guess_key_from_chords(chords)
        metas = {"source": "ceg", "ceg_page": str(printed_p)}
        if lci_nums:
            metas["lci"] = ",".join(str(x) for x in lci_nums)
        if hpd_nums:
            metas["hpd"] = ",".join(str(x) for x in hpd_nums)
        if cs_refs:
            metas["cs"] = ";".join(cs_refs)
        if proj_nums:
            metas["stanzas_projected"] = ",".join(proj_nums)
        if mean_proj_sim is not None:
            metas["projection_confidence"] = f"{mean_proj_sim:.3f}"

        sub = f"CEG p.{printed_p}" + (f" | LCI {','.join(map(str, lci_nums))}" if lci_nums else "")
        cho_text = esd.format_cho(title, sub, key, metas, ["\n\n".join(body_blocks)], score)
        out_path.write_text(cho_text, encoding="utf-8")
        updated += 1
        items.append({
            "file": out_name,
            "title": title,
            "status": "updated",
            "score": score,
            "stanzas_projected": proj_nums,
            "projection_confidence": mean_proj_sim,
        })

    rep_p = REPORTS / "ceg_step1_report.json"
    with open(rep_p, "w", encoding="utf-8") as f:
        json.dump({
            "updated": updated,
            "skipped_reviewed": skipped_reviewed,
            "projected_files": projected_count,
            "items": items,
        }, f, ensure_ascii=False, indent=2)
    print(f"[CEG Step 1] updated={updated}, skipped_reviewed={skipped_reviewed}, projected_files={projected_count}")


if __name__ == "__main__":
    main()
