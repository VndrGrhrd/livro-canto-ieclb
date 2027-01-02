"""Project chords from PDF-matched template stanzas onto extra unchorded stanzas.

Improvements included:
1. Repeat/section marker stripping (//:, ://, (2x), (Estr.), stanza numbers) during syllable
   counting/alignment, keeping exact character indices on the original line.
2. Metric (sinalefa/elision) syllable counting alongside orthographic counting for PT-BR singing.
3. Stress-aware (sílaba tônica) ±1 snapping when template and target syllable counts differ.
4. Non-collision monotonicity so distinct template chords do not collapse onto the same syllable.
5. Anacrusis-aware start/end anchoring.
6. Punctuation-based line-split attempt before falling back to `_project_flattened`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .lyrics_reconciler import CanonicalSection, insert_chords_into_line, normalize_with_map
from .pt_syllabify import VOWELS, strip_accents, syllabify_line_with_spans

_REPEAT_MARKER_RE = re.compile(
    r"(?://:|://|\(\s*(?:estr\.?|estribilho|refr[aã]o|coro|\d+x)\s*\)|^\s*\d+\.\s*)",
    re.IGNORECASE,
)
_ACCENT_CHARS = set("áéíóúâêôãõàÁÉÍÓÚÂÊÔÃÕÀ")
_OXITONA_END_RE = re.compile(r"(?:r|l|z|x|i|is|u|us|im|ins|om|ons|um|uns|ão|ões|ãe|ães)$", re.I)


def strip_repeat_markers_with_map(line: str) -> tuple[str, list[int]]:
    """Strip repeat/section markers while returning a char-index map back to `line`."""
    keep = [True] * len(line)
    for m in _REPEAT_MARKER_RE.finditer(line):
        for i in range(m.start(), m.end()):
            keep[i] = False
    clean_chars: list[str] = []
    index_map: list[int] = []
    for i, ch in enumerate(line):
        if keep[i]:
            clean_chars.append(ch)
            index_map.append(i)
    return "".join(clean_chars), index_map


def _syllabify_clean_mapped(line: str) -> tuple[list[tuple[str, int, int]], list[bool]]:
    """Return (spans, stress_flags) mapped back to original `line` char indices.

    Each span is (syllable_text, orig_start_idx, orig_end_idx).
    """
    clean_line, idx_map = strip_repeat_markers_with_map(line)
    raw_spans = syllabify_line_with_spans(clean_line)
    if not raw_spans or not idx_map:
        return [], []

    # Group spans by word using the is_word_start flag (4th element)
    words: list[list[int]] = []
    cur_word: list[int] = [0]
    for i in range(1, len(raw_spans)):
        if raw_spans[i][3]:
            words.append(cur_word)
            cur_word = [i]
        else:
            cur_word.append(i)
    words.append(cur_word)

    stress_flags = [False] * len(raw_spans)
    for w_indices in words:
        n_w = len(w_indices)
        if n_w == 1:
            # Monosyllables: stressed if accented or content-ish length >= 3
            txt = raw_spans[w_indices[0]][0]
            bare = re.sub(r"[^A-Za-zÀ-ÿ]", "", txt)
            stress_flags[w_indices[0]] = any(c in _ACCENT_CHARS for c in bare) or len(bare) >= 3
            continue
        # 1. Explicit graphic accent wins
        accented = [
            k for k, si in enumerate(w_indices)
            if any(c in _ACCENT_CHARS for c in raw_spans[si][0])
        ]
        if accented:
            stress_flags[w_indices[accented[-1]]] = True
            continue
        # 2. Oxítona endings
        last_word = "".join(re.sub(r"[^A-Za-zÀ-ÿ]", "", raw_spans[si][0]) for si in w_indices)
        if _OXITONA_END_RE.search(strip_accents(last_word).lower()):
            stress_flags[w_indices[-1]] = True
        else:
            # 3. Default paroxítona
            stress_flags[w_indices[-2]] = True

    mapped: list[tuple[str, int, int]] = []
    for syl, cs, ce, _is_ws in raw_spans:
        orig_s = idx_map[min(cs, len(idx_map) - 1)]
        orig_e = idx_map[min(max(cs, ce - 1), len(idx_map) - 1)] + 1
        mapped.append((syl, orig_s, orig_e))
    return mapped, stress_flags


def count_elisions(line: str) -> int:
    """Count likely PT-BR sinalefas (vowel elisions across word boundaries)."""
    clean_line, _ = strip_repeat_markers_with_map(line)
    tokens = [t for t in clean_line.split() if re.search(r"[A-Za-zÀ-ÿ]", t)]
    elisions = 0
    for a, b in zip(tokens, tokens[1:]):
        a_bare = re.sub(r"[^A-Za-zÀ-ÿ]", "", a)
        b_bare = re.sub(r"[^A-Za-zÀ-ÿ]", "", b)
        if not a_bare or not b_bare:
            continue
        last_ch = a_bare[-1]
        first_ch = b_bare[0]
        # Avoid eliding accented final vowels (oxítona, e.g. 'lá', 'pé', 'é')
        if last_ch in VOWELS and last_ch not in _ACCENT_CHARS and first_ch in VOWELS:
            elisions += 1
    return elisions


def metric_syllable_count(line: str) -> int:
    """Poetic/sung syllable count (orthographic minus likely vowel elisions)."""
    spans, _ = _syllabify_clean_mapped(line)
    if not spans:
        return 0
    return max(1, len(spans) - count_elisions(line))


@dataclass
class LineChordTemplate:
    total_syllables: int
    metric_syllables: int = 0
    # List of (syllable_index, chord_str)
    chord_slots: list[tuple[int, str]] = field(default_factory=list)
    # Parallel flags indicating whether each template slot fell on a stressed syllable
    slot_stressed: list[bool] = field(default_factory=list)


def _extract_line_template(line: str, placements: list[tuple[int, str]]) -> LineChordTemplate:
    """Convert character-indexed chord placements on a line into syllable-indexed slots."""
    spans, stress_flags = _syllabify_clean_mapped(line)
    total = len(spans)
    if total == 0:
        return LineChordTemplate(total_syllables=0, metric_syllables=0, chord_slots=[], slot_stressed=[])

    slots: list[tuple[int, str]] = []
    stressed: list[bool] = []
    for char_pos, chord in sorted(placements, key=lambda p: p[0]):
        best_s = min(range(total), key=lambda s: abs(spans[s][1] - char_pos))
        slots.append((best_s, chord))
        stressed.append(stress_flags[best_s] if best_s < len(stress_flags) else False)
    return LineChordTemplate(
        total_syllables=total,
        metric_syllables=max(1, total - count_elisions(line)),
        chord_slots=slots,
        slot_stressed=stressed,
    )


def _project_line(template: LineChordTemplate, target_line: str) -> tuple[list[tuple[int, str]], float]:
    """Project syllable-indexed chord slots onto `target_line`. Returns (placements, line_confidence)."""
    spans, t_stress = _syllabify_clean_mapped(target_line)
    t_total = len(spans)
    if t_total == 0 or not template.chord_slots:
        return [], 1.0 if not template.chord_slots else 0.0

    src_total = max(1, template.total_syllables)
    src_metric = template.metric_syllables or src_total
    tgt_metric = max(1, t_total - count_elisions(target_line))

    placements: list[tuple[int, str]] = []
    prev_target_s: int | None = None
    prev_src_s: int | None = None

    for idx, (s_idx, chord) in enumerate(template.chord_slots):
        is_stressed = template.slot_stressed[idx] if idx < len(template.slot_stressed) else False
        remaining_slots = len(template.chord_slots) - 1 - idx

        if t_total == src_total:
            target_s = s_idx
        elif s_idx == 0:
            # Anchor start (allow +1 upbeat shift only if template chord was stressed and syl 0 is clearly unstressed while syl 1 is stressed)
            if is_stressed and t_total >= 3 and not t_stress[0] and t_stress[1] and t_total > src_total:
                target_s = 1
            else:
                target_s = 0
        elif src_total - 1 - s_idx <= 1:
            # Anchor cadential chords near the end of the line from the end
            dist_from_end = src_total - 1 - s_idx
            target_s = max(0, t_total - 1 - dist_from_end)
        else:
            ratio = s_idx / max(1, src_total - 1)
            target_s = int(round(ratio * (t_total - 1)))
            # Stress-aware ±1 snap when syllable counts differ
            if is_stressed and not (0 <= target_s < t_total and t_stress[target_s]):
                candidates = [c for c in (target_s - 1, target_s + 1) if 0 <= c < t_total and t_stress[c]]
                if candidates:
                    target_s = candidates[0]

        # Non-collision monotonicity: keep distinct chords on distinct syllables when space allows
        if prev_target_s is not None and prev_src_s is not None and s_idx > prev_src_s:
            min_allowed = prev_target_s + 1
            max_allowed = max(min_allowed, t_total - 1 - remaining_slots)
            if target_s < min_allowed and min_allowed < t_total:
                target_s = min(min_allowed, max_allowed)

        target_s = max(0, min(target_s, t_total - 1))
        prev_target_s = target_s
        prev_src_s = s_idx
        placements.append((spans[target_s][1], chord))

    # Confidence uses the better of orthographic vs metric (elided) syllable difference
    diff_ortho = abs(t_total - src_total)
    diff_metric = abs(tgt_metric - src_metric)
    diff = min(diff_ortho, diff_metric)
    if diff == 0:
        conf = 1.0 if diff_ortho == 0 else 0.96
    elif diff == 1:
        conf = 0.90
    elif diff == 2:
        conf = 0.78
    else:
        conf = max(0.35, 1.0 - diff / max(src_total, t_total))
    return placements, conf


def _try_split_lines_to_match(lines: list[str], target_count: int) -> list[str] | None:
    """Try splitting lines on punctuation (;,.) to match `target_count` before flattening."""
    if len(lines) >= target_count:
        return None
    expanded: list[str] = []
    for ln in lines:
        parts = [p.strip() for p in re.split(r"(?<=[;,.:!?])\s+", ln) if p.strip()]
        if len(parts) > 1 and (len(expanded) + len(parts) + (len(lines) - len(expanded) - 1)) <= target_count + 2:
            expanded.extend(parts)
        else:
            expanded.append(ln)
    return expanded if len(expanded) == target_count else None


def _project_flattened(template_sec: CanonicalSection, target_sec: CanonicalSection) -> float:
    """Fallback projection when line counts differ: map chords proportionally across all syllables."""
    src_spans: list[tuple[int, int]] = []  # (line_idx, char_pos)
    src_slots: list[tuple[int, str]] = []
    syl_cursor = 0
    for l_idx, ln in enumerate(template_sec.lines):
        spans, _ = _syllabify_clean_mapped(ln)
        placements = template_sec.chords_per_line[l_idx] if l_idx < len(template_sec.chords_per_line) else []
        for char_pos, chord in placements:
            if spans:
                best_s = min(range(len(spans)), key=lambda s: abs(spans[s][1] - char_pos))
                src_slots.append((syl_cursor + best_s, chord))
        for _sp in spans:
            src_spans.append((l_idx, _sp[1]))
        syl_cursor += len(spans)

    tgt_spans: list[tuple[int, int]] = []  # (line_idx, char_pos)
    for l_idx, ln in enumerate(target_sec.lines):
        spans, _ = _syllabify_clean_mapped(ln)
        for sp in spans:
            tgt_spans.append((l_idx, sp[1]))

    if not src_slots or not tgt_spans or syl_cursor == 0:
        return 0.0

    placements_per_line: list[list[tuple[int, str]]] = [[] for _ in target_sec.lines]
    t_total = len(tgt_spans)
    prev_t_idx: int | None = None
    prev_s_idx: int | None = None
    for s_idx, chord in sorted(src_slots, key=lambda x: x[0]):
        if s_idx == 0:
            t_idx = 0
        elif syl_cursor - 1 - s_idx <= 1:
            t_idx = max(0, t_total - 1 - (syl_cursor - 1 - s_idx))
        else:
            ratio = s_idx / max(1, syl_cursor - 1)
            t_idx = int(round(ratio * (t_total - 1)))
        if prev_t_idx is not None and prev_s_idx is not None and s_idx > prev_s_idx and t_idx <= prev_t_idx:
            t_idx = min(prev_t_idx + 1, t_total - 1)
        t_idx = max(0, min(t_idx, t_total - 1))
        prev_t_idx = t_idx
        prev_s_idx = s_idx
        l_idx, char_pos = tgt_spans[t_idx]
        placements_per_line[l_idx].append((char_pos, chord))

    target_sec.chords_per_line = placements_per_line
    target_sec.chorded_lines = [
        insert_chords_into_line(ln, placements_per_line[i])
        for i, ln in enumerate(target_sec.lines)
    ]
    target_sec.source = "projected"
    # Penalize flattened projection since line counts differed
    syl_ratio = min(syl_cursor, t_total) / max(syl_cursor, t_total)
    target_sec.similarity = round(0.65 * syl_ratio, 3)
    return target_sec.similarity


def project_missing_stanzas(sections: list[CanonicalSection]) -> list[int]:
    """Project chords onto any unchorded sections using PDF-matched templates.

    Returns list of projected section indices.
    """
    projected_indices: list[int] = []

    chorded_verses = [s for s in sections if s.kind == "verse" and s.source == "pdf" and any(s.chords_per_line)]
    chorded_choruses = [s for s in sections if s.kind == "chorus" and s.source == "pdf" and any(s.chords_per_line)]
    any_chorded = chorded_verses + chorded_choruses

    if not any_chorded:
        return projected_indices

    for idx, sec in enumerate(sections):
        if sec.source != "none":
            continue

        # Standalone empty "Refrão" placeholder -> leave as a reference comment
        if not sec.lines:
            sec.source = "chorus_ref"
            sec.similarity = 1.0
            continue

        # If this is a repeated chorus with identical text to a chorded chorus, copy directly
        if sec.kind == "chorus" and chorded_choruses:
            sec_norm, _ = normalize_with_map(" ".join(sec.lines))
            copied = False
            for ch in chorded_choruses:
                ch_norm, _ = normalize_with_map(" ".join(ch.lines))
                if sec_norm == ch_norm and len(sec.lines) == len(ch.lines):
                    sec.chords_per_line = [list(pl) for pl in ch.chords_per_line]
                    sec.chorded_lines = list(ch.chorded_lines)
                    sec.source = "chorus_copy"
                    sec.similarity = 1.0
                    copied = True
                    break
            if copied:
                continue

        # Pick best template (prefer same kind & same line count; fallback to stanza 1 / any chorded)
        pool = chorded_verses if (sec.kind == "verse" and chorded_verses) else (
            chorded_choruses if (sec.kind == "chorus" and chorded_choruses) else any_chorded
        )
        same_len = [t for t in pool if len(t.lines) == len(sec.lines)]
        if not same_len and pool:
            # Try punctuation-based line splitting before falling back to flattened projection
            for cand_t in pool:
                split_tgt = _try_split_lines_to_match(sec.lines, len(cand_t.lines))
                if split_tgt is not None:
                    sec.lines = split_tgt
                    same_len = [cand_t]
                    break

        if same_len:
            # Prefer stanza 1 if available, otherwise closest metric syllable count
            tgt_syls = sum(metric_syllable_count(ln) for ln in sec.lines)
            template = min(
                same_len,
                key=lambda t: (
                    abs(sum(metric_syllable_count(ln) for ln in t.lines) - tgt_syls),
                    0 if t.stanza_num == 1 else 1,
                ),
            )
            placements_per_line: list[list[tuple[int, str]]] = []
            confs: list[float] = []
            for l_idx, ln in enumerate(sec.lines):
                t_pl = template.chords_per_line[l_idx] if l_idx < len(template.chords_per_line) else []
                tmpl = _extract_line_template(template.lines[l_idx], t_pl)
                pl, conf = _project_line(tmpl, ln)
                placements_per_line.append(pl)
                confs.append(conf)
            sec.chords_per_line = placements_per_line
            sec.chorded_lines = [
                insert_chords_into_line(ln, placements_per_line[i])
                for i, ln in enumerate(sec.lines)
            ]
            sec.source = "projected"
            sec.similarity = round(sum(confs) / max(1, len(confs)), 3)
            projected_indices.append(idx)
        else:
            template = pool[0]
            _project_flattened(template, sec)
            projected_indices.append(idx)

    return projected_indices
