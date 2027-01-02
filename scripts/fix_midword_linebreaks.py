#!/usr/bin/env python3
"""Fix broken mid-word line wraps in public/chords/*.cho using PT-BR canonical lyrics.

Rules:
- NEVER modifies files marked `{meta: status reviewed}`.
- Joins line[i] + line[i+1] when line[i] ends with a letter (no trailing punctuation)
  and line[i+1] starts with lowercase letters, such that `wa + wb` is a known word
  in the hymn's OWN canonical lyrics (LCI / HPD / other stanzas) OR in the full
  LCI+HPD Portuguese vocabulary (for clear fragment pairs like `a|mamos`, `con|forto`, `nin|guém`).
- Preserves EVERY [Chord] tag in its exact syllable position!
- Re-breaks merged lines at sentence punctuation (`. ` / `! ` / `? `) when the result
  forms cleaner poetic verses (e.g., LCI 6 / CEG p.8: `...perdão.\nNa casa...`).
- Validates every modified file with `validate_chords.sh` (chordpro CLI).
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path("/var/home/vando/Downloads/Livro de Canto da IECLB")
APP = ROOT / "livro-canto-ieclb"
CHORDS_DIR = APP / "public/chords"
LYRICS_JSON = APP / "public/data/lyrics.json"
LEGADO_JSON = ROOT / "webcrap2-livro-canto/output/legado-hinos.json"
VALIDATE_SH = APP / ".agents/skills/chordpro-ocr/scripts/validate_chords.sh"
REPORT_PATH = APP / "scripts/output_staging/reports/linebreaks_fix_report.json"

CHORD_RE = re.compile(r"\[[^\]]+\]")
WORD_RE = re.compile(r"[A-Za-zÀ-ÿ]+")


def strip_chords(s: str) -> str:
    return CHORD_RE.sub("", s)


def build_vocabularies():
    with open(LYRICS_JSON, encoding="utf-8") as f:
        lci_raw = json.load(f)
    with open(LEGADO_JSON, encoding="utf-8") as f:
        leg_raw = json.load(f)

    global_words: set[str] = set()
    lci_words: dict[str, set[str]] = {}
    hpd_words: dict[str, set[str]] = {}
    lci_raw_text: dict[str, str] = {}

    for k, entry in lci_raw.items():
        txt = entry.get("lyrics", "") if isinstance(entry, dict) else str(entry)
        ws = {w.lower() for w in WORD_RE.findall(txt)}
        lci_words[str(k)] = ws
        lci_raw_text[str(k)] = txt
        global_words.update(ws)

    for entry in leg_raw.values():
        txt = entry.get("lyrics", "")
        ws = {w.lower() for w in WORD_RE.findall(txt)}
        global_words.update(ws)
        hn = entry.get("hpdNum")
        if hn is not None:
            hpd_words[str(hn)] = ws

    return global_words, lci_words, hpd_words, lci_raw_text


def should_join_midword(line_a: str, line_b: str, local_words: set[str], global_words: set[str]) -> tuple[bool, str]:
    pa = strip_chords(line_a).rstrip()
    pb = strip_chords(line_b).lstrip()
    if not pa or not pb:
        return False, ""
    if re.search(r"[.,;:!?)\"/\d\-]$", pa):
        return False, ""
    ma = re.search(r"([A-Za-zÀ-ÿ]+)$", pa)
    mb = re.match(r"^([a-zà-ÿ]+)", pb)
    if not ma or not mb:
        return False, ""
    wa, wb = ma.group(1), mb.group(1)
    joined = (wa + wb).lower()
    # Skip obviously huge concatenations or single-char non-vowel prefixes
    if len(joined) > 22:
        return False, ""
    # Strongest match: joined word appears verbatim in THIS hymn's own lyrics/canonical source
    # AND at least one piece is NOT a common standalone word (or the pair isn't separated by space in canonical text)
    if joined in local_words:
        # Extra guard: don't merge two normal words like "o" + "sol" -> "osol" (not in local_words anyway)
        # or "por" + "que" unless both appear glued in local_words (checked above!).
        return True, f"{wa}|{wb}->{wa + wb}"
    # Global vocabulary match: require at least one fragment NOT in global_words
    if joined in global_words and (wa.lower() not in global_words or wb.lower() not in global_words):
        return True, f"{wa}|{wb}->{wa + wb}"
    return False, ""


def split_sentence_if_helpful(line: str, canon_lines_lower: set[str]) -> list[str]:
    """If a line contains `. ` followed by a capital letter, split only when it matches canonical poetic line starts."""
    plain = strip_chords(line).strip()
    if len(plain) < 55:
        return [line]
    # Look for sentence boundary outside [Chord] tags: `. ` + uppercase letter
    out = []
    # Find candidate split indices in original `line` where plain ends with `. ` or `! ` or `? ` before uppercase
    # (never split after a stanza number like "1. " or "2. ")
    m = re.search(r"(?<!\b\d)([.!?])\s+(?=(?:\[[^\]]+\])?[A-ZÀ-Ý])", line)
    if not m:
        return [line]
    split_pos = m.end()
    left = line[:split_pos].rstrip()
    right = line[split_pos:].lstrip()
    lp = strip_chords(left).strip().lower()
    rp = strip_chords(right).strip().lower()
    if not lp or not rp:
        return [line]
    # Split if left ends a canonical line OR right starts a canonical line (or line is very long > 70 chars)
    if lp in canon_lines_lower or rp in canon_lines_lower or len(plain) >= 65:
        return [left, right]
    return [line]


def fix_file(path: Path, global_words: set[str], lci_words: dict[str, set[str]], hpd_words: dict[str, set[str]], lci_raw_text: dict[str, str]) -> dict | None:
    raw = path.read_text(encoding="utf-8")
    if "{meta: status reviewed}" in raw:
        return None
    if "\n\n" not in raw:
        return None
    header, body = raw.split("\n\n", 1)

    # Gather local words from canonical LCI/HPD match + other lines inside this .cho
    local_words: set[str] = set()
    canon_lines_lower: set[str] = set()

    m_lci = re.search(r"^\{meta:\s*lci\s+(\d+)\}", header, re.M)
    if m_lci:
        lnum = m_lci.group(1)
        local_words.update(lci_words.get(lnum, set()))
        for cl in lci_raw_text.get(lnum, "").splitlines():
            cs = cl.strip().lower()
            if cs:
                canon_lines_lower.add(cs)
    m_hpd = re.search(r"^\{meta:\s*hpd\s+(\d+)\}", header, re.M)
    if m_hpd:
        local_words.update(hpd_words.get(m_hpd.group(1), set()))

    # Also add multi-letter words from body itself (helps with CEG/CONGRENAJE unpublished hymns)
    body_plain = strip_chords(body)
    for w in WORD_RE.findall(body_plain):
        if len(w) >= 3:
            local_words.add(w.lower())

    lines = body.splitlines()
    merged: list[str] = []
    fixes: list[str] = []
    i = 0
    while i < len(lines):
        cur = lines[i]
        cur_s = cur.strip()
        if not cur_s or cur_s.startswith("{"):
            merged.append(cur)
            i += 1
            continue
        while i + 1 < len(lines):
            nxt = lines[i + 1]
            nxt_s = nxt.strip()
            if not nxt_s or nxt_s.startswith("{"):
                break
            ok, desc = should_join_midword(cur_s, nxt_s, local_words, global_words)
            if ok:
                cur_s = cur_s.rstrip() + nxt_s.lstrip()
                fixes.append(desc)
                i += 1
            else:
                break
        merged.append(cur_s)
        i += 1

    if not fixes:
        return None

    # Clean up sentence boundaries after mid-word merges
    final_lines: list[str] = []
    for ln in merged:
        ls = ln.strip()
        if not ls or ls.startswith("{"):
            final_lines.append(ln)
            continue
        final_lines.extend(split_sentence_if_helpful(ln, canon_lines_lower))

    new_text = header + "\n\n" + "\n".join(final_lines).rstrip() + "\n"
    path.write_text(new_text, encoding="utf-8")
    return {"file": path.name, "fixes": fixes}


def main():
    global_words, lci_words, hpd_words, lci_raw_text = build_vocabularies()
    changed = []
    for p in sorted(CHORDS_DIR.glob("*.cho")):
        res = fix_file(p, global_words, lci_words, hpd_words, lci_raw_text)
        if res:
            changed.append(res)

    print(f"Fixed mid-word line breaks in {len(changed)} files (total joins: {sum(len(c['fixes']) for c in changed)})")

    # Validate every modified file with chordpro CLI
    ok_cnt = 0
    fail_cnt = 0
    failed_files = []
    for c in changed:
        fp = CHORDS_DIR / c["file"]
        r = subprocess.run(["bash", str(VALIDATE_SH), str(fp)], capture_output=True, text=True)
        if r.returncode == 0:
            ok_cnt += 1
        else:
            fail_cnt += 1
            failed_files.append(c["file"])

    report = {
        "total_files_fixed": len(changed),
        "total_joins": sum(len(c["fixes"]) for c in changed),
        "validation": {"ok": ok_cnt, "failed": fail_cnt, "failed_files": failed_files},
        "items": changed,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ChordPro validation on modified files: {ok_cnt} OK, {fail_cnt} failed")
    print("Report:", REPORT_PATH)


if __name__ == "__main__":
    main()
