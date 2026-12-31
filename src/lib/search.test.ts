import { filterAndRankHymns, normalizeText } from './search.js';
import type { Hymn, LyricsMap } from './types.js';

const HYMNS: Hymn[] = [
  {
    id: '2',
    lciNum: 2,
    version: null,
    title: 'Bênção',
    authors: { lyrics: 'Wesley Godoy', music: 'Wesley Godoy', translation: null, arrangement: 'Ingo Schreiner' },
    themes: ['Bênção', 'Bênção e Envio'],
    sourceUrl: 'https://www.luterano.org.br/lci-002-bencao/',
    key: 'D',
    pageCount: 1,
    scores: ['scores/lci-002-p1.svg'],
    chordFile: 'chords/lci-002.cho',
    chordStatus: 'draft',
  },
  {
    id: '9',
    lciNum: 9,
    version: null,
    title: 'Esta é tua casa',
    authors: { lyrics: 'Juan Gattinoni', music: 'Juan Gattinoni', translation: 'Nelson Kirst', arrangement: null },
    themes: ['Acolhida', 'Comunidade'],
    sourceUrl: 'https://www.luterano.org.br/lci-09-esta-e-tua-casa/',
    key: 'G',
    pageCount: 1,
    scores: ['scores/lci-009-p1.svg'],
    chordFile: 'chords/lci-009.cho',
    chordStatus: 'draft',
  },
  {
    id: '395',
    lciNum: 395,
    version: null,
    title: 'Castelo forte',
    authors: { lyrics: 'Martinho Lutero', music: 'Martinho Lutero', translation: null, arrangement: null },
    themes: ['Reforma', 'Confiança'],
    sourceUrl: null,
    key: 'C',
    pageCount: 1,
    scores: ['scores/lci-395-p1.svg'],
    chordFile: 'chords/lci-395.cho',
    chordStatus: 'draft',
  },
];

const LYRICS: LyricsMap = {
  '9': {
    lyrics: 'Se vens de longe, ou de bem perto,\nesta é tua casa e faremos festa de peito aberto.',
    sourceUrl: 'https://www.luterano.org.br/lci-09-esta-e-tua-casa/',
  },
};

describe('search', () => {
  test('normalizes accents and case', () => {
    expect(normalizeText('  Bênção e Ação de Graças  ')).toBe('bencao e acao de gracas');
  });

  test('matches exact LCI number first', () => {
    const res = filterAndRankHymns(HYMNS, '395', null, LYRICS);
    expect(res).toHaveLength(1);
    expect(res[0].hymn.id).toBe('395');
  });

  test('matches title without accents', () => {
    const res = filterAndRankHymns(HYMNS, 'bencao', null, LYRICS);
    expect(res.map((r) => r.hymn.id)).toContain('2');
  });

  test('matches by author or translator', () => {
    const res = filterAndRankHymns(HYMNS, 'Nelson Kirst', null, LYRICS);
    expect(res).toHaveLength(1);
    expect(res[0].hymn.id).toBe('9');
  });

  test('matches inside lyrics and returns snippet', () => {
    const res = filterAndRankHymns(HYMNS, 'festa de peito aberto', null, LYRICS);
    expect(res).toHaveLength(1);
    expect(res[0].hymn.id).toBe('9');
    expect(res[0].matchedSnippet).toContain('faremos festa de peito aberto');
  });

  test('filters by selected liturgical theme', () => {
    const res = filterAndRankHymns(HYMNS, '', 'Reforma', LYRICS);
    expect(res).toHaveLength(1);
    expect(res[0].hymn.id).toBe('395');
  });
});
