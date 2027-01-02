export type HymnSource = 'lci' | 'hpd' | 'ceg' | 'congrenaje' | 'wc3';
export type ChordStatus = 'approved' | 'reviewed' | 'draft' | 'missing';

export interface HymnAuthors {
  lyrics: string | null;
  music: string | null;
  translation: string | null;
  arrangement: string | null;
}

export interface ChordVersion {
  id: string;
  label: string;
  source: HymnSource;
  file: string;
  key: string | null;
  status: ChordStatus;
  scoreFiles: string[];
}

export interface Hymn {
  id: string;
  lciNum: number | null;
  version: string | null;
  title: string;
  authors: HymnAuthors;
  themes: string[];
  sourceUrl: string | null;
  key: string | null;
  pageCount: number;
  scores: string[];
  chordFile: string;
  chordStatus: ChordStatus;
  hpdNums?: number[];
  cegPages?: number[];
  congrenajePages?: number[];
  sources?: HymnSource[];
  chordVersions?: ChordVersion[];
  searchHint?: string;
}

export interface CatalogData {
  version: number;
  generatedAt: string;
  totalHymns: number;
  totalLci?: number;
  totalNew?: number;
  themes: string[];
  hymns: Hymn[];
}

export interface LyricsEntry {
  lyrics: string;
  sourceUrl: string | null;
}

export type LyricsMap = Record<string, LyricsEntry>;

export type ViewMode = 'score' | 'chords' | 'lyrics';
export type ScoreLayout = 'single' | 'double';
export type IndexTab = 'numeric' | 'alpha' | 'themes';

export type Route =
  | { name: 'index' }
  | { name: 'hymn'; id: string };
