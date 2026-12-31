export interface HymnAuthors {
  lyrics: string | null;
  music: string | null;
  translation: string | null;
  arrangement: string | null;
}

export interface Hymn {
  id: string;
  lciNum: number;
  version: string | null;
  title: string;
  authors: HymnAuthors;
  themes: string[];
  sourceUrl: string | null;
  key: string | null;
  pageCount: number;
  scores: string[];
  chordFile: string;
  chordStatus: 'draft' | 'reviewed' | 'missing';
}

export interface CatalogData {
  version: number;
  generatedAt: string;
  totalHymns: number;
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
