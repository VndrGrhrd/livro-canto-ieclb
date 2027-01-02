"""Deterministic Brazilian Portuguese syllabifier for chord alignment & projection.

Usage:
    python3 scripts/pt_syllabify.py "seguir-te coração saúde"
"""

from __future__ import annotations

import re
import sys
import unicodedata

VOWELS = set("aeiouáéíóúâêîôûãõàüAEIOUÁÉÍÓÚÂÊÎÔÛÃÕÀÜ")
STRONG_VOWELS = set("aeoáéíóúâêôãõàAEOÁÉÍÓÚÂÊÔÃÕÀ")
WEAK_VOWELS = set("iuüIUÜ")
ACCENTED_WEAK = set("íúÍÚ")

# Inseparable consonant clusters (onset clusters) and digraphs
INSEPARABLE_PAIRS = {
    "ch", "lh", "nh",
    "bl", "cl", "fl", "gl", "pl", "tl",
    "br", "cr", "dr", "fr", "gr", "pr", "tr", "vr",
}


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def is_vowel(ch: str) -> bool:
    return ch in VOWELS


def _is_diphthong(v1: str, v2: str, prev_ch: str = "") -> bool:
    """Return True if v1+v2 stay in the same syllable (diphthong / qu / gu)."""
    l1, l2 = v1.lower(), v2.lower()
    if prev_ch.lower() in {"q", "g"} and l1 == "u" and l2 in "eiaáoéí":
        return True
    if l2 in ACCENTED_WEAK or l1 in ACCENTED_WEAK:
        return False
    if strip_accents(l1) == strip_accents(l2):
        return False
    if (l1 == "ã" and l2 in {"o", "e"}) or (l1 == "õ" and l2 == "e"):
        return True
    if l1 in STRONG_VOWELS and l2 in WEAK_VOWELS:
        return True
    if l1 in WEAK_VOWELS and l2 in (STRONG_VOWELS | WEAK_VOWELS):
        return True
    return False


def syllabify_word(word: str) -> list[str]:
    """Split a single Portuguese word into syllables.

    Preserves leading/trailing punctuation and hyphenated enclitics
    (e.g. 'seguir-te' -> ['se', 'guir', '-te']).
    """
    if not word:
        return []

    if "-" in word and not word.startswith("-") and not word.endswith("-"):
        parts = word.split("-")
        out: list[str] = []
        for idx, part in enumerate(parts):
            syls = syllabify_word(part)
            if idx > 0 and syls:
                syls[0] = "-" + syls[0]
            out.extend(syls)
        return out

    m = re.match(r"^([^A-Za-zÀ-ÿ]*)([A-Za-zÀ-ÿ]+)([^A-Za-zÀ-ÿ]*)$", word)
    if not m:
        return [word]
    lead, core, trail = m.groups()
    if len(core) <= 2:
        return [word]

    n = len(core)
    vowel_pos: list[int] = []
    i = 0
    while i < n:
        ch = core[i]
        if (
            ch.lower() == "u"
            and i > 0
            and core[i - 1].lower() in {"q", "g"}
            and i + 1 < n
            and is_vowel(core[i + 1])
        ):
            i += 1
            continue
        if is_vowel(ch):
            vowel_pos.append(i)
        i += 1

    if len(vowel_pos) <= 1:
        return [word]

    nuclei: list[tuple[int, int]] = []
    cur_s = vowel_pos[0]
    cur_e = vowel_pos[0]
    for vp in vowel_pos[1:]:
        if vp == cur_e + 1:
            prev_ch = core[cur_s - 1] if cur_s > 0 else ""
            if _is_diphthong(core[cur_e], core[vp], prev_ch):
                cur_e = vp
                continue
        nuclei.append((cur_s, cur_e))
        cur_s = vp
        cur_e = vp
    nuclei.append((cur_s, cur_e))

    if len(nuclei) <= 1:
        return [word]

    splits: list[int] = []
    for k in range(len(nuclei) - 1):
        end_prev = nuclei[k][1]
        start_next = nuclei[k + 1][0]
        gap = start_next - end_prev - 1

        if gap == 0:
            splits.append(start_next)
        elif gap == 1:
            splits.append(end_prev + 1)
        elif gap == 2:
            c1 = core[end_prev + 1].lower()
            c2 = core[end_prev + 2].lower()
            pair = c1 + c2
            if pair in INSEPARABLE_PAIRS or (c2 == "u" and c1 in {"q", "g"}):
                splits.append(end_prev + 1)
            else:
                splits.append(end_prev + 2)
        else:
            last2 = core[start_next - 2 : start_next].lower()
            if last2 in INSEPARABLE_PAIRS or (
                last2[0] in {"q", "g"} and last2[1] == "u"
            ):
                splits.append(start_next - 2)
            else:
                splits.append(start_next - 1)

    syllables: list[str] = []
    prev = 0
    for sp in splits:
        syllables.append(core[prev:sp])
        prev = sp
    syllables.append(core[prev:])

    syllables[0] = lead + syllables[0]
    syllables[-1] = syllables[-1] + trail
    return syllables


def syllabify_line_with_spans(line: str) -> list[tuple[str, int, int, bool]]:
    """Split a line into syllables with character spans in the original line.

    Returns list of (syllable_text, start_char_idx, end_char_idx, is_word_start).
    """
    result: list[tuple[str, int, int, bool]] = []
    for m in re.finditer(r"\S+", line):
        word = m.group(0)
        word_start = m.start()
        if re.fullmatch(r"[\d.:\|/\-—–,;!?\"'()]+", word):
            continue
        syls = syllabify_word(word)
        pos = word_start
        for s_idx, syl in enumerate(syls):
            end = pos + len(syl)
            clean_offset = 0
            while clean_offset < len(syl) and not syl[clean_offset].isalpha():
                clean_offset += 1
            ins_pos = pos + clean_offset if clean_offset < len(syl) else pos
            result.append((syl, ins_pos, end, s_idx == 0))
            pos = end
    return result


def snap_to_syllable_start(line: str, char_idx: int) -> int:
    """Snap a character index in `line` to the start of the nearest syllable."""
    spans = syllabify_line_with_spans(line)
    if not spans:
        return max(0, min(char_idx, len(line)))

    for _syl, start, end, _ws in spans:
        if start <= char_idx < end:
            return start

    best = min(spans, key=lambda sp: abs(sp[1] - char_idx))
    return best[1]


if __name__ == "__main__":
    sample = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "seguir-te coração saúde"
    for w in sample.split():
        print(f"{w} -> {'-'.join(syllabify_word(w))}")
