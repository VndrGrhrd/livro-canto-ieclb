import Fuse from 'fuse.js';
import type { Hymn, HymnSource, LyricsMap } from './types.js';

export interface SearchResult {
  hymn: Hymn;
  score: number;
  matchedSnippet?: string;
}

interface SearchDoc {
  hymn: Hymn;
  title: string;
  titlePhon: string;
  hint: string;
  hintPhon: string;
  authors: string;
  themes: string;
}

const fuseCache = new WeakMap<Hymn[], Fuse<SearchDoc>>();

export function normalizeText(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

/**
 * Lightweight Brazilian Portuguese phonetic normalizer used alongside Fuse.js
 * so common spelling variations (e.g., bensao/bencao, y/i, w/v, z/s, ss/s,
 * ph/f, c/s before e|i, qu/k, ch/x, silent h, double letters) match naturally.
 */
export function phoneticPt(value: string): string {
  return normalizeText(value)
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\bnh/g, 'n')
    .replace(/ph/g, 'f')
    .replace(/ch|sh/g, 'x')
    .replace(/qu(?=[ei])/g, 'k')
    .replace(/qu/g, 'kv')
    .replace(/(?:sc|xc)(?=[ei])/g, 's')
    .replace(/c(?=[ei])/g, 's')
    .replace(/g(?=[ei])/g, 'j')
    .replace(/c/g, 'k')
    .replace(/w/g, 'v')
    .replace(/y/g, 'i')
    .replace(/z/g, 's')
    .replace(/h/g, '')
    .replace(/m(?=\s|$|[^aeiou])/g, 'n')
    .replace(/([a-z])\1+/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}

function formatAuthorsForSearch(hymn: Hymn): string {
  const { lyrics, music, translation, arrangement } = hymn.authors;
  return [lyrics, music, translation, arrangement].filter(Boolean).join(' ');
}

function getFuseIndex(hymns: Hymn[]): Fuse<SearchDoc> {
  const cached = fuseCache.get(hymns);
  if (cached) return cached;

  const docs: SearchDoc[] = hymns.map((hymn) => {
    const titleNorm = normalizeText(hymn.title);
    const hintNorm = normalizeText(hymn.searchHint ?? '');
    return {
      hymn,
      title: titleNorm,
      titlePhon: phoneticPt(titleNorm),
      hint: hintNorm,
      hintPhon: phoneticPt(hintNorm),
      authors: normalizeText(formatAuthorsForSearch(hymn)),
      themes: normalizeText(hymn.themes.join(' ')),
    };
  });

  const fuse = new Fuse(docs, {
    includeScore: true,
    ignoreLocation: true,
    threshold: 0.36,
    minMatchCharLength: 2,
    keys: [
      { name: 'title', weight: 0.45 },
      { name: 'titlePhon', weight: 0.3 },
      { name: 'hint', weight: 0.12 },
      { name: 'hintPhon', weight: 0.08 },
      { name: 'themes', weight: 0.03 },
      { name: 'authors', weight: 0.02 },
    ],
  });

  fuseCache.set(hymns, fuse);
  return fuse;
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

function parseIndexQuery(q: string): { kind: 'lci' | 'hpd' | 'ceg' | 'cong'; num: number } | null {
  const m = q.match(/^(lci|hpd|ceg|congrenaje|cong|cnje)\s*(?:p\.?\s*)?(\d+)$/);
  if (!m) return null;
  const rawKind = m[1];
  const num = Number(m[2]);
  if (rawKind === 'lci') return { kind: 'lci', num };
  if (rawKind === 'hpd') return { kind: 'hpd', num };
  if (rawKind === 'ceg') return { kind: 'ceg', num };
  return { kind: 'cong', num };
}

function hymnSortNum(hymn: Hymn): number {
  if (hymn.lciNum !== null) return hymn.lciNum;
  if (hymn.hpdNums?.length) return 10000 + hymn.hpdNums[0];
  if (hymn.cegPages?.length) return 20000 + hymn.cegPages[0];
  if (hymn.congrenajePages?.length) return 30000 + hymn.congrenajePages[0];
  return 40000;
}

export function hymnHasSource(hymn: Hymn, source: HymnSource): boolean {
  if (hymn.sources?.length) {
    if (source === 'ceg') {
      return hymn.sources.includes('ceg') || hymn.sources.includes('wc3');
    }
    return hymn.sources.includes(source);
  }
  return source === 'lci' && hymn.lciNum !== null;
}

export function filterAndRankHymns(
  hymns: Hymn[],
  query: string,
  selectedTheme: string | null,
  lyricsMap: LyricsMap = {},
  selectedSource: HymnSource | null = null,
): SearchResult[] {
  const q = normalizeText(query);
  const qPhon = q ? phoneticPt(q) : '';
  const themeNorm = selectedTheme ? normalizeText(selectedTheme) : null;
  const idxQuery = q ? parseIndexQuery(q) : null;
  const isPureDigits = /^\d+$/.test(q);
  const digitNum = isPureDigits ? Number(q) : null;
  const qDigits = digitNum !== null ? String(digitNum) : '';

  const matchesFilters = (hymn: Hymn): boolean => {
    if (selectedSource && !hymnHasSource(hymn, selectedSource)) return false;
    if (themeNorm && !hymn.themes.some((t) => normalizeText(t) === themeNorm)) return false;
    return true;
  };

  const results: SearchResult[] = [];
  const seen = new Set<string>();

  for (const hymn of hymns) {
    if (!matchesFilters(hymn)) continue;

    if (!q) {
      results.push({ hymn, score: 0 });
      continue;
    }

    const numStr = hymn.lciNum !== null ? String(hymn.lciNum) : '';
    const hpdNums = hymn.hpdNums ?? [];
    const cegPages = hymn.cegPages ?? [];
    const congPages = hymn.congrenajePages ?? [];

    // Explicit index queries: "LCI 29", "HPD 130", "CEG 3", "CEG p.3", "CNJE 12"
    if (idxQuery) {
      if (idxQuery.kind === 'lci' && hymn.lciNum === idxQuery.num) {
        results.push({ hymn, score: 110 });
        seen.add(hymn.id);
        continue;
      }
      if (idxQuery.kind === 'hpd' && hpdNums.includes(idxQuery.num)) {
        results.push({ hymn, score: 108 });
        seen.add(hymn.id);
        continue;
      }
      if (idxQuery.kind === 'ceg' && cegPages.includes(idxQuery.num)) {
        results.push({ hymn, score: 108 });
        seen.add(hymn.id);
        continue;
      }
      if (idxQuery.kind === 'cong' && congPages.includes(idxQuery.num)) {
        results.push({ hymn, score: 108 });
        seen.add(hymn.id);
        continue;
      }
      continue;
    }

    // Pure numeric search: match LCI exact, then HPD/CEG/CNJE exact, then LCI prefix
    if (digitNum !== null) {
      if (numStr === qDigits) {
        results.push({ hymn, score: 100 });
        seen.add(hymn.id);
        continue;
      }
      if (hpdNums.includes(digitNum)) {
        results.push({ hymn, score: 96 });
        seen.add(hymn.id);
        continue;
      }
      if (cegPages.includes(digitNum) || congPages.includes(digitNum)) {
        results.push({ hymn, score: 92 });
        seen.add(hymn.id);
        continue;
      }
      if (numStr && numStr.startsWith(qDigits)) {
        results.push({ hymn, score: 90 });
        seen.add(hymn.id);
        continue;
      }
    }

    const titleNorm = normalizeText(hymn.title);
    const authorsNorm = normalizeText(formatAuthorsForSearch(hymn));
    const themesNorm = hymn.themes.map(normalizeText).join(' ');

    if (titleNorm.startsWith(q)) {
      results.push({ hymn, score: 80 });
      seen.add(hymn.id);
      continue;
    }

    if (titleNorm.includes(q)) {
      results.push({ hymn, score: 70 });
      seen.add(hymn.id);
      continue;
    }

    if (hymn.searchHint && normalizeText(hymn.searchHint).includes(q)) {
      const hintLine = hymn.searchHint
        .split(' | ')
        .find((l) => normalizeText(l).includes(q));
      results.push({
        hymn,
        score: 62,
        matchedSnippet: hintLine ?? hymn.searchHint,
      });
      seen.add(hymn.id);
      continue;
    }

    if (themesNorm.includes(q)) {
      results.push({ hymn, score: 55 });
      seen.add(hymn.id);
      continue;
    }

    if (authorsNorm.includes(q)) {
      results.push({ hymn, score: 50 });
      seen.add(hymn.id);
      continue;
    }

    const lyricsEntry = (numStr ? lyricsMap[numStr] : undefined) ?? lyricsMap[hymn.id];
    if (lyricsEntry && normalizeText(lyricsEntry.lyrics).includes(q)) {
      results.push({
        hymn,
        score: 40,
        matchedSnippet: extractSnippet(lyricsEntry.lyrics, q),
      });
      seen.add(hymn.id);
    }
  }

  // Fuse.js fuzzy + phonetic fallback (for typos & Portuguese phonetic variations)
  if (q && !idxQuery && !isPureDigits && q.length >= 3) {
    const fuse = getFuseIndex(hymns);
    const fuseHits = new Map<string, { hymn: Hymn; score: number }>();

    for (const hit of fuse.search(q)) {
      const { hymn } = hit.item;
      if (seen.has(hymn.id) || !matchesFilters(hymn)) continue;
      const rank = Math.round((1 - (hit.score ?? 1)) * 38);
      fuseHits.set(hymn.id, { hymn, score: rank });
    }

    if (qPhon && qPhon !== q && qPhon.length >= 3) {
      for (const hit of fuse.search(qPhon)) {
        const { hymn } = hit.item;
        if (seen.has(hymn.id) || !matchesFilters(hymn)) continue;
        const rank = Math.round((1 - (hit.score ?? 1)) * 36);
        const prev = fuseHits.get(hymn.id);
        if (!prev || rank > prev.score) {
          fuseHits.set(hymn.id, { hymn, score: rank });
        }
      }
    }

    for (const entry of fuseHits.values()) {
      results.push(entry);
    }
  }

  if (q) {
    results.sort(
      (a, b) =>
        b.score - a.score ||
        hymnSortNum(a.hymn) - hymnSortNum(b.hymn) ||
        a.hymn.title.localeCompare(b.hymn.title, 'pt-BR', { sensitivity: 'base' }),
    );
  }

  return results;
}
