#!/usr/bin/env python3
"""
Safely integrate staged hymns, ChordPro versions, scores (.svg and .png),
and cross-index metadata from scripts/output_staging/ into public/.

Rules:
- Never overwrites existing lci-*.cho or any file with {meta: status reviewed}.
- Never overwrites existing lci-*.svg in public/scores/.
- Groups versions belonging to the same LCI hymn under chordVersions[].
- Adds non-LCI hymns as new entries without colliding with LCI numeric IDs.
- Idempotent: re-running produces the same clean catalog.json.
"""

from __future__ import annotations

import json
import re
import shutil
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STAGING = ROOT / "scripts" / "output_staging"
PUBLIC = ROOT / "public"
PUBLIC_CHORDS = PUBLIC / "chords"
PUBLIC_SCORES = PUBLIC / "scores"
PUBLIC_DATA = PUBLIC / "data"
CATALOG_PATH = PUBLIC_DATA / "catalog.json"
LYRICS_PATH = PUBLIC_DATA / "lyrics.json"
CROSS_INDEX_SRC = STAGING / "cross_index.json"
CROSS_INDEX_DST = PUBLIC_DATA / "cross_index.json"

SOURCES = ("ceg", "congrenaje", "legado", "wc3")
SOURCE_ORDER = {"lci": 0, "ceg": 1, "congrenaje": 2, "hpd": 3, "wc3": 4}
SOURCE_TO_KEY = {"ceg": "ceg", "congrenaje": "congrenaje", "legado": "hpd", "wc3": "wc3"}


def norm(value: str | None) -> str:
    if not value:
        return ""
    s = unicodedata.normalize("NFD", value)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
    return s


def slugify(value: str, max_len: int = 48) -> str:
    s = norm(value).replace(" ", "-")
    s = re.sub(r"-+", "-", s).strip("-")
    return s[:max_len].rstrip("-") or "hino"


def is_reviewed_file(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:2000]
    except OSError:
        return False
    return bool(re.search(r"\{meta:\s*status\s+reviewed\s*\}", head, re.IGNORECASE))


def parse_cho_metadata(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="ignore")

    def tag(name: str) -> str | None:
        m = re.search(rf"\{{{name}:\s*([^}}]+)\}}", text, re.IGNORECASE)
        return m.group(1).strip() if m else None

    def meta(name: str) -> str | None:
        m = re.search(rf"\{{meta:\s*{name}\s+([^}}]+)\}}", text, re.IGNORECASE)
        return m.group(1).strip() if m else None

    status_raw = (meta("status") or "draft").lower()
    if status_raw not in ("approved", "reviewed", "draft"):
        status_raw = "draft"

    # Extract authors from subtitle (e.g. "L: Foo | M: Bar | A: Baz")
    subtitle = tag("subtitle") or ""
    authors = {"lyrics": None, "music": None, "translation": None, "arrangement": None}
    for part in re.split(r"\s*\|\s*", subtitle):
        if m := re.match(r"^(?:L|Letra)\s*:\s*(.+)$", part, re.IGNORECASE):
            authors["lyrics"] = m.group(1).strip()
        elif m := re.match(r"^(?:L\s+e\s+M)\s*:\s*(.+)$", part, re.IGNORECASE):
            authors["lyrics"] = m.group(1).strip()
            authors["music"] = m.group(1).strip()
        elif m := re.match(r"^(?:M|Música|Musica)\s*:\s*(.+)$", part, re.IGNORECASE):
            authors["music"] = m.group(1).strip()
        elif m := re.match(r"^(?:T|Tradução|Traducao)\s*:\s*(.+)$", part, re.IGNORECASE):
            authors["translation"] = m.group(1).strip()
        elif m := re.match(r"^(?:A|Arr|Arranjo)\s*:\s*(.+)$", part, re.IGNORECASE):
            authors["arrangement"] = m.group(1).strip()

    # Extract first verse line & chorus line (with chords stripped) for search
    body_lines: list[str] = []
    chorus_line: str | None = None
    in_chorus = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        low = line.lower()
        if low.startswith("{start_of_chorus") or low.startswith("{soc"):
            in_chorus = True
            continue
        if low.startswith("{end_of_chorus") or low.startswith("{eoc"):
            in_chorus = False
            continue
        if line.startswith("{"):
            continue
        clean = re.sub(r"\[[^\]]*\]", "", line)
        clean = re.sub(r"\s+", " ", clean).strip()
        if not clean:
            continue
        if in_chorus and chorus_line is None:
            chorus_line = clean
        body_lines.append(clean)

    first_line = body_lines[0] if body_lines else None
    if first_line:
        first_line = re.sub(r"^\d+\.\s*", "", first_line).strip()

    lci_val = int(meta("lci")) if (meta("lci") or "").isdigit() else None
    hpd_val = int(meta("hpd")) if (meta("hpd") or "").isdigit() else None
    ceg_page = int(meta("ceg_page")) if (meta("ceg_page") or "").isdigit() else None
    cong_page = int(meta("cong_page")) if (meta("cong_page") or "").isdigit() else None

    return {
        "title": tag("title") or path.stem,
        "subtitle": subtitle or None,
        "key": tag("key"),
        "status": status_raw,
        "authors": authors,
        "lci": lci_val,
        "hpd": hpd_val,
        "ceg_page": ceg_page,
        "cong_page": cong_page,
        "variant": meta("variant"),
        "pdf": meta("pdf"),
        "first_line": first_line,
        "chorus_line": chorus_line,
        "plain_lyrics": "\n".join(body_lines) if body_lines else None,
    }


def make_variant_label(source_dir: str, stem: str, meta: dict[str, Any]) -> str:
    if source_dir == "ceg":
        page = meta.get("ceg_page")
        return f"CEG p.{page} (Simplificada)" if page else "CEG (Simplificada)"
    if source_dir == "congrenaje":
        page = meta.get("cong_page")
        return f"CNJE {page}" if page else "CNJE"

    # Extract readable hint from filename/variant slug for legado & wc3
    hint_src = (meta.get("variant") or stem).lower()
    tags: list[str] = []
    if "letra-cifra" in hint_src or "letra_cifra" in hint_src or "cifrada" in hint_src:
        tags.append("Letra Cifrada")
    elif "piano-facil" in hint_src or "piano_facil" in hint_src:
        tags.append("Piano fácil")
    elif "piano" in hint_src:
        tags.append("Piano")
    if "coro-3v" in hint_src or "3v" in hint_src:
        tags.append("3 vozes")
    elif "4v" in hint_src:
        tags.append("4 vozes")
    elif "2v" in hint_src:
        tags.append("2 vozes")
    elif "1v" in hint_src and "Letra Cifrada" not in tags:
        tags.append("1 voz")
    if "violao" in hint_src or "guitarra" in hint_src:
        tags.append("Violão")
    if "flauta" in hint_src:
        tags.append("Flauta")
    if "orgao" in hint_src:
        tags.append("Órgão")
    if "div-instrumen" in hint_src or "instrumen" in hint_src:
        tags.append("Instrumental")

    detail = f" ({', '.join(tags[:2])})" if tags else ""
    if source_dir == "legado":
        return f"HPD{detail}" if detail else "HPD Legado"
    return f"CEG{detail}"


def find_score_files(source_dir: str, stem: str, available_scores: list[Path]) -> list[str]:
    prefix = f"{stem}-p"
    matched: list[tuple[int, str]] = []
    for p in available_scores:
        if p.suffix.lower() not in (".svg", ".png"):
            continue
        if p.stem == stem:
            matched.append((1, f"scores/{p.name}"))
        elif p.name.startswith(prefix):
            page_part = p.stem[len(prefix):]
            page_num = int(page_part) if page_part.isdigit() else 999
            matched.append((page_num, f"scores/{p.name}"))
    matched.sort(key=lambda t: (t[0], t[1]))
    return [rel for _, rel in matched]


def copy_assets() -> tuple[int, int, int, int]:
    PUBLIC_CHORDS.mkdir(parents=True, exist_ok=True)
    PUBLIC_SCORES.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA.mkdir(parents=True, exist_ok=True)

    copied_chords = 0
    skipped_chords = 0
    for src in SOURCES:
        src_dir = STAGING / src
        if not src_dir.exists():
            continue
        for cho in sorted(src_dir.glob("*.cho")):
            dst = PUBLIC_CHORDS / cho.name
            if dst.name.startswith("lci-") or is_reviewed_file(dst):
                skipped_chords += 1
                continue
            shutil.copy2(cho, dst)
            copied_chords += 1

    copied_scores = 0
    skipped_scores = 0
    for src in SOURCES:
        src_dir = STAGING / "scores" / src
        if not src_dir.exists():
            continue
        for score in sorted(src_dir.iterdir()):
            if score.suffix.lower() not in (".svg", ".png"):
                continue
            dst = PUBLIC_SCORES / score.name
            if dst.name.startswith("lci-"):
                skipped_scores += 1
                continue
            shutil.copy2(score, dst)
            copied_scores += 1

    if CROSS_INDEX_SRC.exists():
        shutil.copy2(CROSS_INDEX_SRC, CROSS_INDEX_DST)

    return copied_chords, skipped_chords, copied_scores, skipped_scores


def build_unified_catalog() -> dict[str, Any]:
    existing = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    cross_index = json.loads(CROSS_INDEX_SRC.read_text(encoding="utf-8"))

    # Keep only canonical LCI entries (idempotent re-runs)
    lci_hymns: list[dict[str, Any]] = []
    for h in existing["hymns"]:
        hid = str(h.get("id", ""))
        if hid.startswith(("hpd-", "ceg-", "cong-", "wc3-")):
            continue
        if h.get("lciNum") is None:
            continue
        lci_file = PUBLIC / h["chordFile"]
        lci_status = h.get("chordStatus", "draft")
        if lci_file.exists():
            txt = lci_file.read_text(encoding="utf-8", errors="ignore")[:1500]
            if m := re.search(r"\{meta:\s*status\s+([^}]+)\}", txt, re.IGNORECASE):
                st = m.group(1).strip().lower()
                if st in ("approved", "reviewed", "draft"):
                    lci_status = st

        clean_h = {
            "id": str(h["id"]),
            "lciNum": int(h["lciNum"]),
            "version": h.get("version"),
            "title": h["title"],
            "authors": h.get("authors", {"lyrics": None, "music": None, "translation": None, "arrangement": None}),
            "themes": list(h.get("themes", [])),
            "sourceUrl": h.get("sourceUrl"),
            "key": h.get("key"),
            "pageCount": len(h.get("scores", [])) or h.get("pageCount", 1),
            "scores": list(h.get("scores", [])),
            "chordFile": h["chordFile"],
            "chordStatus": lci_status,
            "hpdNums": [],
            "cegPages": [],
            "congrenajePages": [],
            "sources": ["lci"],
            "chordVersions": [
                {
                    "id": "lci",
                    "label": "LCI (Original)",
                    "source": "lci",
                    "file": h["chordFile"],
                    "key": h.get("key"),
                    "status": lci_status,
                    "scoreFiles": list(h.get("scores", [])),
                }
            ],
        }
        lci_hymns.append(clean_h)

    lci_by_num: dict[int, list[dict[str, Any]]] = {}
    lci_by_title: dict[str, list[dict[str, Any]]] = {}
    lci_by_title_no_art: dict[str, list[dict[str, Any]]] = {}
    lci_by_first_line: dict[str, list[dict[str, Any]]] = {}

    GENERIC_LITURGICAL = {"aleluia", "santo", "gloria", "amem", "kyrie", "senhor tende piedade"}

    def strip_articles(s: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"\b(a|o|as|os)\b", "", s)).strip()

    def first_norm_line(text: str) -> str:
        for raw_ln in (text or "").splitlines():
            n = norm(re.sub(r"^\d+\.\s*", "", raw_ln))
            if len(n) >= 14:
                return n
        return ""

    existing_lyrics = json.loads(LYRICS_PATH.read_text(encoding="utf-8")) if LYRICS_PATH.exists() else {}

    for h in lci_hymns:
        lci_by_num.setdefault(h["lciNum"], []).append(h)
        tn = norm(h["title"])
        lci_by_title.setdefault(tn, []).append(h)
        ta = strip_articles(tn)
        if ta:
            lci_by_title_no_art.setdefault(ta, []).append(h)
        if tn not in GENERIC_LITURGICAL:
            le = existing_lyrics.get(str(h["lciNum"]))
            if le:
                fl = first_norm_line(le.get("lyrics", ""))
                if fl:
                    lci_by_first_line.setdefault(fl, []).append(h)
            if len(tn) >= 14:
                lci_by_first_line.setdefault(tn, []).append(h)

    # Apply cross_index links to LCI hymns
    by_lci = cross_index.get("byLci", {})
    for num_str, info in by_lci.items():
        if not num_str.isdigit():
            continue
        num = int(num_str)
        for h in lci_by_num.get(num, []):
            h["hpdNums"] = sorted({int(x) for x in info.get("hpdNums", [])})
            h["cegPages"] = sorted({int(x) for x in info.get("cegPages", [])})
            h["congrenajePages"] = sorted({int(x) for x in info.get("congrenajePages", [])})
            if h["hpdNums"] and "hpd" not in h["sources"]:
                h["sources"].append("hpd")
            if h["cegPages"] and "ceg" not in h["sources"]:
                h["sources"].append("ceg")
            if h["congrenajePages"] and "congrenaje" not in h["sources"]:
                h["sources"].append("congrenaje")

    # Build lookup maps from cross_index
    hpd_to_lci: dict[int, list[int]] = {}
    hpd_meta: dict[int, dict[str, Any]] = {}
    for hpd_str, entries in cross_index.get("byHpd", {}).items():
        if not hpd_str.isdigit():
            continue
        hnum = int(hpd_str)
        lnums = sorted({int(e["lciNum"]) for e in entries if e.get("lciNum")})
        if lnums:
            hpd_to_lci[hnum] = lnums
        if entries:
            hpd_meta[hnum] = entries[0]

    ceg_page_to_lci: dict[int, list[int]] = {}
    ceg_page_to_hpd: dict[int, list[int]] = {}
    for e in cross_index.get("ceg", []):
        p = e.get("printedPage")
        if p is not None:
            pi = int(p)
            if e.get("lciNums"):
                ceg_page_to_lci[pi] = [int(x) for x in e["lciNums"]]
            if e.get("hpdNums"):
                ceg_page_to_hpd[pi] = [int(x) for x in e["hpdNums"]]

    cong_page_to_lci: dict[int, list[int]] = {}
    cong_page_to_hpd: dict[int, list[int]] = {}
    for e in cross_index.get("congrenaje", []):
        p = e.get("page")
        if p is not None:
            pi = int(p)
            if e.get("lciNums"):
                cong_page_to_lci[pi] = [int(x) for x in e["lciNums"]]
            if e.get("hpdNums"):
                cong_page_to_hpd[pi] = [int(x) for x in e["hpdNums"]]

    all_scores_by_src = {
        src: sorted((STAGING / "scores" / src).iterdir()) if (STAGING / "scores" / src).exists() else []
        for src in SOURCES
    }

    # Group unpublished/new hymns
    new_groups: dict[str, dict[str, Any]] = {}
    new_lyrics: dict[str, dict[str, Any]] = {}

    attached_to_lci = 0
    added_versions_new = 0

    for src in SOURCES:
        src_key = SOURCE_TO_KEY[src]
        src_dir = STAGING / src
        if not src_dir.exists():
            continue

        for cho in sorted(src_dir.glob("*.cho")):
            meta = parse_cho_metadata(cho)
            score_files = find_score_files(src, cho.stem, all_scores_by_src[src])
            rel_file = f"chords/{cho.name}"
            label = make_variant_label(src, cho.stem, meta)
            version_obj = {
                "id": cho.stem,
                "label": label,
                "source": src_key,
                "file": rel_file,
                "key": meta["key"],
                "status": meta["status"],
                "scoreFiles": score_files,
            }

            # Try to match to an existing LCI hymn
            target_lci_nums: list[int] = []
            if meta["lci"] and meta["lci"] in lci_by_num:
                target_lci_nums = [meta["lci"]]
            elif meta["hpd"] and meta["hpd"] in hpd_to_lci:
                target_lci_nums = [n for n in hpd_to_lci[meta["hpd"]] if n in lci_by_num]
            elif meta["ceg_page"] and meta["ceg_page"] in ceg_page_to_lci:
                target_lci_nums = [n for n in ceg_page_to_lci[meta["ceg_page"]] if n in lci_by_num]
            elif meta["cong_page"] and meta["cong_page"] in cong_page_to_lci:
                target_lci_nums = [n for n in cong_page_to_lci[meta["cong_page"]] if n in lci_by_num]

            matched_hymns: list[dict[str, Any]] = []
            if target_lci_nums:
                for n in target_lci_nums:
                    matched_hymns.extend(lci_by_num.get(n, []))
            else:
                tn = norm(meta["title"])
                if tn and tn in lci_by_title:
                    matched_hymns = lci_by_title[tn]
                elif tn and strip_articles(tn) in lci_by_title_no_art:
                    matched_hymns = lci_by_title_no_art[strip_articles(tn)]
                elif tn and tn not in GENERIC_LITURGICAL and len(tn) >= 14:
                    # Prefix match against LCI title / first verse line (e.g. "Jesus, em tua presença" -> LCI 20)
                    for k, vals in lci_by_first_line.items():
                        if len(vals) == 1 and (
                            tn == k
                            or k.startswith(tn + " ")
                            or (len(k) >= 14 and tn.startswith(k + " "))
                        ):
                            matched_hymns = vals
                            break
                if not matched_hymns and meta["first_line"]:
                    fn = norm(meta["first_line"])
                    if len(fn) >= 16 and fn in lci_by_first_line and len(lci_by_first_line[fn]) == 1:
                        cand = lci_by_first_line[fn][0]
                        if norm(cand["title"]) not in GENERIC_LITURGICAL:
                            matched_hymns = [cand]

            if matched_hymns:
                for h in matched_hymns:
                    if not any(v["file"] == rel_file for v in h["chordVersions"]):
                        h["chordVersions"].append(version_obj)
                    if src_key not in h["sources"]:
                        h["sources"].append(src_key)
                    if meta["hpd"] and meta["hpd"] not in h["hpdNums"]:
                        h["hpdNums"].append(meta["hpd"])
                        h["hpdNums"].sort()
                    if meta["ceg_page"] and meta["ceg_page"] not in h["cegPages"]:
                        h["cegPages"].append(meta["ceg_page"])
                        h["cegPages"].sort()
                    if meta["cong_page"] and meta["cong_page"] not in h["congrenajePages"]:
                        h["congrenajePages"].append(meta["cong_page"])
                        h["congrenajePages"].sort()
                    # Save extra search hints if missing
                    hint_parts = [p for p in (meta["first_line"], meta["chorus_line"]) if p]
                    if hint_parts and not h.get("searchHint"):
                        h["searchHint"] = " | ".join(hint_parts)
                attached_to_lci += 1
                continue

            # Not in LCI -> group as new hymn entry
            hpd_num = meta["hpd"]
            if not hpd_num and meta["ceg_page"] and meta["ceg_page"] in ceg_page_to_hpd:
                hpd_num = ceg_page_to_hpd[meta["ceg_page"]][0]
            if not hpd_num and meta["cong_page"] and meta["cong_page"] in cong_page_to_hpd:
                hpd_num = cong_page_to_hpd[meta["cong_page"]][0]

            if hpd_num:
                gkey = f"hpd:{hpd_num}"
                gid = f"hpd-{hpd_num}"
            elif src == "ceg" and meta["ceg_page"]:
                gkey = f"ceg:{meta['ceg_page']}"
                gid = f"ceg-p{meta['ceg_page']}"
            elif src == "congrenaje" and meta["cong_page"]:
                gkey = f"cong:{meta['cong_page']}"
                gid = f"cong-p{meta['cong_page']}"
            else:
                tn = norm(meta["title"]) or cho.stem
                gkey = f"title:{tn}"
                gid = f"wc3-{slugify(tn)}"

            if gkey not in new_groups:
                theme_list: list[str] = []
                if hpd_num and hpd_num in hpd_meta and hpd_meta[hpd_num].get("theme"):
                    theme_list.append(hpd_meta[hpd_num]["theme"])
                new_groups[gkey] = {
                    "id": gid,
                    "lciNum": None,
                    "version": None,
                    "title": meta["title"],
                    "authors": dict(meta["authors"]),
                    "themes": theme_list,
                    "sourceUrl": None,
                    "key": meta["key"],
                    "pageCount": len(score_files) or 1,
                    "scores": list(score_files),
                    "chordFile": rel_file,
                    "chordStatus": meta["status"],
                    "hpdNums": [hpd_num] if hpd_num else [],
                    "cegPages": [meta["ceg_page"]] if meta["ceg_page"] else [],
                    "congrenajePages": [meta["cong_page"]] if meta["cong_page"] else [],
                    "sources": [src_key],
                    "chordVersions": [version_obj],
                }
                hint_parts = [p for p in (meta["first_line"], meta["chorus_line"]) if p]
                if hint_parts:
                    new_groups[gkey]["searchHint"] = " | ".join(hint_parts)
                if meta["plain_lyrics"]:
                    new_lyrics[gid] = {
                        "lyrics": meta["plain_lyrics"],
                        "sourceUrl": None,
                    }
            else:
                g = new_groups[gkey]
                g["chordVersions"].append(version_obj)
                if src_key not in g["sources"]:
                    g["sources"].append(src_key)
                if hpd_num and hpd_num not in g["hpdNums"]:
                    g["hpdNums"].append(hpd_num)
                    g["hpdNums"].sort()
                if meta["ceg_page"] and meta["ceg_page"] not in g["cegPages"]:
                    g["cegPages"].append(meta["ceg_page"])
                    g["cegPages"].sort()
                if meta["cong_page"] and meta["cong_page"] not in g["congrenajePages"]:
                    g["congrenajePages"].append(meta["cong_page"])
                    g["congrenajePages"].sort()
                # Prefer non-empty authors / key / reviewed status as primary
                for ak, av in meta["authors"].items():
                    if av and not g["authors"].get(ak):
                        g["authors"][ak] = av
                if not g["key"] and meta["key"]:
                    g["key"] = meta["key"]
                if not g["scores"] and score_files:
                    g["scores"] = list(score_files)
                    g["pageCount"] = len(score_files)
                if gid not in new_lyrics and meta["plain_lyrics"]:
                    new_lyrics[g["id"]] = {"lyrics": meta["plain_lyrics"], "sourceUrl": None}
            added_versions_new += 1

    # Ensure unique IDs across new entries (safety guard)
    seen_ids = {h["id"] for h in lci_hymns}
    new_hymns: list[dict[str, Any]] = []
    for g in new_groups.values():
        base_id = g["id"]
        gid = base_id
        suffix = 2
        while gid in seen_ids:
            gid = f"{base_id}-{suffix}"
            suffix += 1
        if gid != base_id and base_id in new_lyrics:
            new_lyrics[gid] = new_lyrics.pop(base_id)
        g["id"] = gid
        seen_ids.add(gid)
        # Sort chordVersions by source order then label
        g["chordVersions"].sort(key=lambda v: (SOURCE_ORDER.get(v["source"], 9), v["label"]))
        # Keep primary chordFile/scores aligned with first version
        first_v = g["chordVersions"][0]
        g["chordFile"] = first_v["file"]
        g["chordStatus"] = first_v["status"]
        g["key"] = first_v["key"] or g["key"]
        g["scores"] = list(first_v["scoreFiles"])
        g["pageCount"] = len(first_v["scoreFiles"]) or 1
        g["sources"].sort(key=lambda s: SOURCE_ORDER.get(s, 9))
        new_hymns.append(g)

    # Sort LCI chordVersions (LCI always first!)
    for h in lci_hymns:
        h["chordVersions"].sort(key=lambda v: (SOURCE_ORDER.get(v["source"], 9), v["label"]))
        h["sources"].sort(key=lambda s: SOURCE_ORDER.get(s, 9))

    # Sort new hymns: HPD numeric first, then CEG, CONGRENAJE, WC3 alphabetically
    def new_sort_key(h: dict[str, Any]) -> tuple[int, int, str]:
        if h["hpdNums"]:
            return (0, h["hpdNums"][0], norm(h["title"]))
        if h["cegPages"]:
            return (1, h["cegPages"][0], norm(h["title"]))
        if h["congrenajePages"]:
            return (2, h["congrenajePages"][0], norm(h["title"]))
        return (3, 0, norm(h["title"]))

    new_hymns.sort(key=new_sort_key)

    all_hymns = lci_hymns + new_hymns

    # Rebuild themes list preserving existing ones plus any new HPD themes
    theme_set = set(existing.get("themes", []))
    for h in all_hymns:
        for t in h.get("themes", []):
            theme_set.add(t)
    themes = sorted(theme_set, key=lambda s: norm(s))

    catalog = {
        "version": 2,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "totalHymns": len(all_hymns),
        "totalLci": len(lci_hymns),
        "totalNew": len(new_hymns),
        "themes": themes,
        "hymns": all_hymns,
    }
    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Merge plain lyrics for new hymns into lyrics.json without overwriting LCI entries
    lyrics_map: dict[str, Any] = {}
    if LYRICS_PATH.exists():
        lyrics_map = json.loads(LYRICS_PATH.read_text(encoding="utf-8"))
    # Remove previously generated non-LCI keys for idempotency
    lyrics_map = {k: v for k, v in lyrics_map.items() if not k.startswith(("hpd-", "ceg-", "cong-", "wc3-"))}
    for gid, entry in new_lyrics.items():
        if gid not in lyrics_map:
            lyrics_map[gid] = entry
    LYRICS_PATH.write_text(json.dumps(lyrics_map, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "lci_hymns": len(lci_hymns),
        "new_hymns": len(new_hymns),
        "total_hymns": len(all_hymns),
        "attached_to_lci": attached_to_lci,
        "new_version_files": added_versions_new,
        "multi_version_hymns": sum(1 for h in all_hymns if len(h["chordVersions"]) > 1),
        "new_lyrics_added": len(new_lyrics),
    }


def main() -> None:
    c_ok, c_skip, s_ok, s_skip = copy_assets()
    stats = build_unified_catalog()
    print(f"Chords copied: {c_ok}, preserved/skipped: {c_skip}")
    print(f"Scores copied: {s_ok}, preserved/skipped: {s_skip}")
    print(f"Catalog stats: {json.dumps(stats, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
