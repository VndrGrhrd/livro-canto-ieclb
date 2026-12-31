import type { Hymn, LyricsMap } from './types.js';

export interface SearchResult {
  hymn: Hymn;
  score: number;
  matchedSnippet?: string;
}

export function normalizeText(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function formatAuthorsForSearch(hymn: Hymn): string {
  const { lyrics, music, translation, arrangement } = hymn.authors;
  return [lyrics, music, translation, arrangement].filter(Boolean).join(' ');
}

function extractSnippet(lyrics: string, normalizedQuery: string): string | undefined {
  const lines = lyrics.split('\n');
  for (const line of lines) {
    if (normalizeText(line).includes(normalizedQuery)) {
      return line.trim();
    }
  }
  return undefined;
}

export function filterAndRankHymns(
  hymns: Hymn[],
  query: string,
  selectedTheme: string | null,
  lyricsMap: LyricsMap = {},
): SearchResult[] {
  const q = normalizeText(query);
  const themeNorm = selectedTheme ? normalizeText(selectedTheme) : null;

  const results: SearchResult[] = [];

  for (const hymn of hymns) {
    if (themeNorm) {
      const hasTheme = hymn.themes.some((t) => normalizeText(t) === themeNorm);
      if (!hasTheme) continue;
    }

    if (!q) {
      results.push({ hymn, score: 0 });
      continue;
    }

    const numStr = String(hymn.lciNum);
    const titleNorm = normalizeText(hymn.title);
    const authorsNorm = normalizeText(formatAuthorsForSearch(hymn));
    const themesNorm = hymn.themes.map(normalizeText).join(' ');

    if (q === numStr || q === `lci ${numStr}`) {
      results.push({ hymn, score: 100 });
      continue;
    }

    if (numStr.startsWith(q) && /^\d+$/.test(q)) {
      results.push({ hymn, score: 90 });
      continue;
    }

    if (titleNorm.startsWith(q)) {
      results.push({ hymn, score: 80 });
      continue;
    }

    if (titleNorm.includes(q)) {
      results.push({ hymn, score: 70 });
      continue;
    }

    if (themesNorm.includes(q)) {
      results.push({ hymn, score: 55 });
      continue;
    }

    if (authorsNorm.includes(q)) {
      results.push({ hymn, score: 50 });
      continue;
    }

    const lyricsEntry = lyricsMap[numStr];
    if (lyricsEntry && normalizeText(lyricsEntry.lyrics).includes(q)) {
      results.push({
        hymn,
        score: 40,
        matchedSnippet: extractSnippet(lyricsEntry.lyrics, q),
      });
    }
  }

  if (q) {
    results.sort((a, b) => b.score - a.score || a.hymn.lciNum - b.hymn.lciNum);
  }

  return results;
}
