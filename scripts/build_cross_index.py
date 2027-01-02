#!/usr/bin/env python3
"""Build a unified cross-reference index across LCI, HPD (webcrap2), CEG, CONGRENAJE 2025, and webcrap3."""
import json
import os
import re
import subprocess
import unicodedata

ROOT = "/var/home/vando/Downloads/Livro de Canto da IECLB"
OUT_DIR = f"{ROOT}/livro-canto-ieclb/scripts/output_staging"
os.makedirs(f"{OUT_DIR}/reports", exist_ok=True)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def main():
    # 1. LCI catalog
    with open(f"{ROOT}/livro-canto-ieclb/public/data/catalog.json", encoding="utf-8") as f:
        lci_cat = json.load(f)
    lci_hymns = lci_cat["hymns"]

    lci_by_num = {}
    lci_by_norm_title = {}
    for h in lci_hymns:
        num = h.get("lciNum")
        if num is not None:
            lci_by_num.setdefault(int(num), []).append(h["id"])
        nt = norm(h.get("title", ""))
        if nt:
            lci_by_norm_title.setdefault(nt, []).append(h["id"])

    # 2. HPD / webcrap2 indices-ref.json + legado-hinos.json
    with open(f"{ROOT}/webcrap2-livro-canto/output/indices-ref.json", encoding="utf-8") as f:
        idx2 = json.load(f)
    with open(f"{ROOT}/webcrap2-livro-canto/output/legado-hinos.json", encoding="utf-8") as f:
        legado = json.load(f)

    hpd_map = {}
    for e in idx2["entries"]:
        hpd = e.get("hpdNum")
        lci = e.get("lciNum")
        slug = e.get("slug")
        if hpd is not None:
            hpd_map.setdefault(int(hpd), []).append({
                "slug": slug,
                "title": e.get("title"),
                "lciNum": int(lci) if lci is not None else None,
                "theme": e.get("theme"),
                "inLci": bool(e.get("inLci")),
                "hasLegado": slug in legado,
            })

    # Reverse LCI -> HPD
    lci_to_hpd = {}
    for hpd_num, items in hpd_map.items():
        for it in items:
            if it["lciNum"] is not None:
                lci_to_hpd.setdefault(it["lciNum"], set()).add(hpd_num)

    # 3. CEG (cantando_em_grupos.pdf) — note printed page N = PDF page N+2
    with open(f"{ROOT}/webcrap3-livro-canto/output/ceg-index.json", encoding="utf-8") as f:
        ceg_idx = json.load(f)
    ceg_pdf = f"{ROOT}/webcrap3-livro-canto/cantando_em_grupos.pdf"

    ceg_page_refs = {}
    for pdf_p in range(5, 118):
        txt = subprocess.check_output(
            ["pdftotext", "-f", str(pdf_p), "-l", str(pdf_p), ceg_pdf, "-"],
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", "ignore")
        refs = re.findall(r"\b(LCI|HPD(?:\s+II|\s+I)?|CS\s+I+|CEG)\s+(\d+)\b", txt)
        ceg_page_refs[pdf_p] = {
            "lci": sorted({int(n) for k, n in refs if k == "LCI"}),
            "hpd": sorted({int(n) for k, n in refs if k.startswith("HPD")}),
            "cs": sorted({f"{k} {n}" for k, n in refs if k.startswith("CS")}),
        }

    ceg_entries = []
    lci_to_ceg = {}
    for entry in ceg_idx:
        printed_p = int(entry["page"])
        pdf_p = printed_p + 2
        refs = ceg_page_refs.get(pdf_p, {"lci": [], "hpd": [], "cs": []})
        # Also match title
        title_lci_ids = lci_by_norm_title.get(norm(entry["title"]), [])
        matched_lci_nums = set(refs["lci"])
        for lid in title_lci_ids:
            m = re.match(r"^(\d+)", str(lid))
            if m:
                matched_lci_nums.add(int(m.group(1)))
        for ln in matched_lci_nums:
            lci_to_ceg.setdefault(ln, set()).add(printed_p)
        ceg_entries.append({
            "title": entry["title"],
            "printedPage": printed_p,
            "pdfPage": pdf_p,
            "lciNums": sorted(matched_lci_nums),
            "hpdNums": refs["hpd"],
            "csRefs": refs["cs"],
        })

    # 4. CONGRENAJE 2025 alphabetical index (page 6)
    cong_pdf = f"{ROOT}/Cancioneiro-E-BOOK-CONGRENAJE-2025.pdf"
    txt6 = subprocess.check_output(
        ["pdftotext", "-f", "6", "-l", "6", cong_pdf, "-"],
        stderr=subprocess.DEVNULL,
    ).decode("utf-8", "ignore")
    cong_entries = []
    lci_to_cong = {}
    for line in txt6.splitlines():
        m = re.match(r"^(.*?)\.{3,}\s*(\d+)\s*$", line.strip())
        if not m:
            continue
        title = m.group(1).strip()
        pg = int(m.group(2))
        base_t = re.sub(r"\s*/\s*\d{4}$", "", title).strip()
        matched_ids = lci_by_norm_title.get(norm(base_t), [])
        matched_lci_nums = sorted({int(re.match(r"^(\d+)", str(x)).group(1)) for x in matched_ids if re.match(r"^(\d+)", str(x))})
        for ln in matched_lci_nums:
            lci_to_cong.setdefault(ln, set()).add(pg)
        cong_entries.append({
            "title": title,
            "page": pg,
            "lciNums": matched_lci_nums,
            "hpdNums": sorted({hn for ln in matched_lci_nums for hn in lci_to_hpd.get(ln, set())}),
        })

    # 5. Unified lookup by LCI num
    by_lci = {}
    for ln in sorted(lci_by_num.keys()):
        by_lci[str(ln)] = {
            "ids": lci_by_num[ln],
            "hpdNums": sorted(lci_to_hpd.get(ln, set())),
            "cegPages": sorted(lci_to_ceg.get(ln, set())),
            "congrenajePages": sorted(lci_to_cong.get(ln, set())),
        }

    cross = {
        "summary": {
            "lciHymns": len(lci_hymns),
            "hpdNums": len(hpd_map),
            "hpdLinkedToLci": len({h for ls in lci_to_hpd.values() for h in ls}),
            "legadoHymns": len(legado),
            "cegEntries": len(ceg_entries),
            "cegLinkedToLci": sum(1 for e in ceg_entries if e["lciNums"]),
            "congrenajeEntries": len(cong_entries),
            "congrenajeLinkedToLci": sum(1 for e in cong_entries if e["lciNums"]),
        },
        "byLci": by_lci,
        "byHpd": {str(k): v for k, v in sorted(hpd_map.items())},
        "ceg": ceg_entries,
        "congrenaje": cong_entries,
    }

    out_path = f"{OUT_DIR}/cross_index.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(cross, f, ensure_ascii=False, indent=2)

    print("Wrote", out_path)
    print(json.dumps(cross["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
