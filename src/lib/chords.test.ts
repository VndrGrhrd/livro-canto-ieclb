import { renderChordSheet, parseChordPro, transposeSong } from './chords.js';

const SAMPLE_CHO = `{title: LCI 2 — Bênção}
{subtitle: L e M: Wesley Godoy | A: Ingo Schreiner}
{key: D}
{meta: lci 2}
{meta: status draft}

Que a [D]graça do [D/F#]Senhor [G]Jesus [Em]e o amor
{soc}
[F#m]de Deus, o [Bm]Pai, [Em]e a [A7]comunhão [D]reine aqui.
{eoc}
`;

describe('chords (ChordSheetJS wrapper)', () => {
  test('parses metadata, key, draft status and chorus sections', () => {
    const doc = renderChordSheet(SAMPLE_CHO, 0);
    expect(doc.title).toBe('LCI 2 — Bênção');
    expect(doc.subtitle).toBe('L e M: Wesley Godoy | A: Ingo Schreiner');
    expect(doc.originalKey).toBe('D');
    expect(doc.displayKey).toBe('D');
    expect(doc.isDraft).toBe(true);
    expect(doc.paragraphs.some((p) => p.type === 'chorus')).toBe(true);
    expect(doc.plainLyrics).toContain('Que a graça do Senhor Jesus');
  });

  test('transposes standard and slash chords accurately (+2 semitones)', () => {
    const doc = renderChordSheet(SAMPLE_CHO, 2);
    expect(doc.originalKey).toBe('D');
    expect(doc.displayKey).toBe('E');
    const allChords = doc.paragraphs
      .flatMap((p) => p.lines)
      .flatMap((l) => l.pairs)
      .map((pair) => pair.chords)
      .filter(Boolean);
    expect(allChords).toContain('E');
    expect(allChords).toContain('E/G#');
    expect(allChords).toContain('A');
    expect(allChords).toContain('F#m');
    expect(allChords).toContain('G#m');
    expect(allChords).toContain('B7');
  });

  test('uses flat notation when transposing to flat keys (D -> F, +3 semitones)', () => {
    const song = transposeSong(parseChordPro(SAMPLE_CHO), 3);
    expect(song.key).toBe('F');
    const doc = renderChordSheet(SAMPLE_CHO, 3);
    const allChords = doc.paragraphs
      .flatMap((p) => p.lines)
      .flatMap((l) => l.pairs)
      .map((pair) => pair.chords)
      .filter(Boolean);
    expect(allChords).toContain('Bb');
  });

  test('full octave transposition (+12) returns original chords', () => {
    const doc = renderChordSheet(SAMPLE_CHO, 12);
    expect(doc.displayKey).toBe('D');
  });

  test('marks reviewed files (without draft meta) as non-draft', () => {
    const reviewed = SAMPLE_CHO.replace('{meta: status draft}', '{meta: status reviewed}');
    const doc = renderChordSheet(reviewed, 0);
    expect(doc.isDraft).toBe(false);
  });

  test('renders continuous unbroken lyricLine with aligned chordLine above', () => {
    const dense = '{title: Teste}\n1. [Dm]Se[Gm/Bb]nhor [Gm]Je[A]sus, con[Am][D]fian[G]te.\n';
    const doc = renderChordSheet(dense, 0);
    const line = doc.paragraphs[0].lines[0];
    expect(line.lyricLine).toBe('1. Senhor Jesus, confiante.');
    expect(line.chordLine).toContain('Dm');
    expect(line.chordLine).toContain('Gm/Bb');
    expect(line.chordLine).toContain('Am D');
  });
});
