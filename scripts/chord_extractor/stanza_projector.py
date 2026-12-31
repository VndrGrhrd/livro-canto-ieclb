"""Project chords from PDF-matched template stanzas onto extra unchorded stanzas."""

from __future__ import annotations

from dataclasses import dataclass

from .lyrics_reconciler import CanonicalSection, insert_chords_into_line, normalize_with_map
from .pt_syllabify import syllabify_line_with_spans


@dataclass
class LineChordTemplate:
    total_syllables: int
    # List of (syllable_index, chord_str)
    chord_slots: list[tuple[int, str]]


def _extract_line_template(line: str, placements: list[tuple[int, str]]) -> LineChordTemplate:
    """Convert character-indexed chord placements on a line into syllable-indexed slots."""
    spans = syllabify_line_with_spans(line)
    total = len(spans)
    if total == 0:
        return LineChordTemplate(total_syllables=0, chord_slots=[])

    slots: list[tuple[int, str]] = []
    for char_pos, chord in placements:
        # Find nearest syllable index
        best_s = min(range(total), key=lambda s: abs(spans[s][1] - char_pos))
        slots.append((best_s, chord))
    return LineChordTemplate(total_syllables=total, chord_slots=slots)


def _project_line(template: LineChordTemplate, target_line: str) -> tuple[list[tuple[int, str]], float]:
    """Project syllable-indexed chord slots onto `target_line`. Returns (placements, line_confidence)."""
    spans = syllabify_line_with_spans(target_line)
    t_total = len(spans)
    if t_total == 0 or not template.chord_slots:
        return [], 1.0 if not template.chord_slots else 0.0

    src_total = max(1, template.total_syllables)
    placements: list[tuple[int, str]] = []

    for s_idx, chord in template.chord_slots:
        if t_total == src_total:
            target_s = s_idx
        elif s_idx == 0:
            target_s = 0
        elif src_total - 1 - s_idx <= 1:
            # Anchor cadential chords near the end of the line from the end
            dist_from_end = src_total - 1 - s_idx
            target_s = max(0, t_total - 1 - dist_from_end)
        else:
            ratio = s_idx / max(1, src_total - 1)
            target_s = int(round(ratio * (t_total - 1)))
        target_s = max(0, min(target_s, t_total - 1))
        placements.append((spans[target_s][1], chord))

    diff = abs(t_total - src_total)
    # Confidence: 1.0 for exact match, 0.9 for +-1 syllable, 0.78 for +-2, lower beyond
    if diff == 0:
        conf = 1.0
    elif diff == 1:
        conf = 0.90
    elif diff == 2:
        conf = 0.78
    else:
        conf = max(0.35, 1.0 - diff / max(src_total, t_total))
    return placements, conf


def _project_flattened(template_sec: CanonicalSection, target_sec: CanonicalSection) -> float:
    """Fallback projection when line counts differ: map chords proportionally across all syllables."""
    src_spans: list[tuple[int, int]] = []  # (line_idx, char_pos)
    src_slots: list[tuple[int, str]] = []
    syl_cursor = 0
    for l_idx, ln in enumerate(template_sec.lines):
        spans = syllabify_line_with_spans(ln)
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
        for sp in syllabify_line_with_spans(ln):
            tgt_spans.append((l_idx, sp[1]))

    if not src_slots or not tgt_spans or syl_cursor == 0:
        return 0.0

    placements_per_line: list[list[tuple[int, str]]] = [[] for _ in target_sec.lines]
    t_total = len(tgt_spans)
    for s_idx, chord in src_slots:
        if s_idx == 0:
            t_idx = 0
        elif syl_cursor - 1 - s_idx <= 1:
            t_idx = max(0, t_total - 1 - (syl_cursor - 1 - s_idx))
        else:
            ratio = s_idx / max(1, syl_cursor - 1)
            t_idx = int(round(ratio * (t_total - 1)))
        t_idx = max(0, min(t_idx, t_total - 1))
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
        if same_len:
            # Prefer stanza 1 if available, otherwise closest total syllable count
            tgt_syls = sum(len(syllabify_line_with_spans(ln)) for ln in sec.lines)
            template = min(
                same_len,
                key=lambda t: (
                    abs(sum(len(syllabify_line_with_spans(ln)) for ln in t.lines) - tgt_syls),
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
