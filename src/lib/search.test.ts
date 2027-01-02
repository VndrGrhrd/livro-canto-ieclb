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
  {
    id: '29',
    lciNum: 29,
    version: null,
    title: 'Senhor, tu nos chamaste',
    authors: { lyrics: null, music: null, translation: null, arrangement: null },
    themes: ['Chamado'],
    sourceUrl: null,
    key: 'Bm',
    pageCount: 1,
    scores: ['scores/lci-029-p1.svg'],
    chordFile: 'chords/lci-029.cho',
    chordStatus: 'draft',
    hpdNums: [130],
    cegPages: [3],
    congrenajePages: [],
    sources: ['lci', 'ceg', 'hpd'],
    searchHint: 'Vem, Senhor, nos guiar | Aleluia, Senhor',
  },
  {
    id: 'cong-p12',
    lciNum: null,
    version: null,
    title: 'Jesus, em tua presença',
    authors: { lyrics: null, music: null, translation: null, arrangement: null },
    themes: [],
    sourceUrl: null,
    key: 'G',
    pageCount: 2,
    scores: ['scores/cong-p012-jesus-em-tua-presenca-p1.png'],
    chordFile: 'chords/cong-p012-jesus-em-tua-presenca.cho',
    chordStatus: 'draft',
    hpdNums: [],
    cegPages: [],
    congrenajePages: [12],
    sources: ['congrenaje'],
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

  test('ignores leading zeros in numeric search', () => {
    expect(filterAndRankHymns(HYMNS, '02', null, LYRICS).map((r) => r.hymn.id)).toContain('2');
    expect(filterAndRankHymns(HYMNS, '002', null, LYRICS)[0].hymn.id).toBe('2');
    expect(filterAndRankHymns(HYMNS, '009', null, LYRICS)[0].hymn.id).toBe('9');
    expect(filterAndRankHymns(HYMNS, 'LCI 029', null, LYRICS).map((r) => r.hymn.id)).toEqual(['29']);
  });

  test('matches by HPD, CEG, and CONGRENAJE indices', () => {
    expect(filterAndRankHymns(HYMNS, 'HPD 130', null, LYRICS).map((r) => r.hymn.id)).toEqual(['29']);
    expect(filterAndRankHymns(HYMNS, 'CEG 3', null, LYRICS).map((r) => r.hymn.id)).toEqual(['29']);
    expect(filterAndRankHymns(HYMNS, 'CEG p.3', null, LYRICS).map((r) => r.hymn.id)).toEqual(['29']);
    expect(filterAndRankHymns(HYMNS, 'CONGRENAJE 12', null, LYRICS).map((r) => r.hymn.id)).toEqual(['cong-p12']);
    expect(filterAndRankHymns(HYMNS, 'CNJE 12', null, LYRICS).map((r) => r.hymn.id)).toEqual(['cong-p12']);
  });

  test('matches by source filter', () => {
    const res = filterAndRankHymns(HYMNS, '', null, LYRICS, 'congrenaje');
    expect(res.map((r) => r.hymn.id)).toEqual(['cong-p12']);
  });

  test('matches inside searchHint (first verse / chorus line)', () => {
    const res = filterAndRankHymns(HYMNS, 'Aleluia, Senhor', null, LYRICS);
    expect(res).toHaveLength(1);
    expect(res[0].hymn.id).toBe('29');
    expect(res[0].matchedSnippet).toBe('Aleluia, Senhor');
  });

  test('matches by phonetic similarity and small typos', () => {
    // Phonetic variation: "bensao" -> "Bênção", "caztelo" / "castello" -> "Castelo forte"
    expect(filterAndRankHymns(HYMNS, 'bensao', null, LYRICS).map((r) => r.hymn.id)).toContain('2');
    expect(filterAndRankHymns(HYMNS, 'castello', null, LYRICS).map((r) => r.hymn.id)).toContain('395');
    // Typo (1 edit): "jezus presensa" -> "Jesus, em tua presença"
    expect(filterAndRankHymns(HYMNS, 'jezus presensa', null, LYRICS).map((r) => r.hymn.id)).toContain('cong-p12');
    // Typo (1 edit): "senor chamast" -> "Senhor, tu nos chamaste"
    expect(filterAndRankHymns(HYMNS, 'senor chamast', null, LYRICS).map((r) => r.hymn.id)).toContain('29');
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
