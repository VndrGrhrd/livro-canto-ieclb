import type { Hymn } from './types.js';

const CACHE_SCORES = 'lci-scores-assets';
const CACHE_DATA = 'lci-data-chords';

export interface OfflineCacheResult {
  total: number;
  cached: number;
  failed: number;
}

function cacheNameFor(url: string): string {
  return /\/scores\/.*\.(svg|png)$/i.test(url) ? CACHE_SCORES : CACHE_DATA;
}

function toAbsoluteUrl(relativePath: string): string {
  return new URL(relativePath, window.location.href).href;
}

export function collectSetlistAssets(hymns: Hymn[]): string[] {
  const urls = new Set<string>(['data/catalog.json', 'data/lyrics.json']);
  for (const hymn of hymns) {
    if (hymn.chordVersions && hymn.chordVersions.length > 0) {
      for (const v of hymn.chordVersions) {
        if (v.file) urls.add(v.file);
        for (const s of v.scoreFiles) {
          if (s) urls.add(s);
        }
      }
    } else {
      if (hymn.chordFile) urls.add(hymn.chordFile);
      for (const s of hymn.scores) {
        if (s) urls.add(s);
      }
    }
  }
  return Array.from(urls);
}

export async function checkSetlistOffline(hymns: Hymn[]): Promise<OfflineCacheResult> {
  const assets = collectSetlistAssets(hymns);
  if (typeof caches === 'undefined') {
    return { total: assets.length, cached: 0, failed: 0 };
  }
  let cached = 0;
  for (const rel of assets) {
    const abs = toAbsoluteUrl(rel);
    const cache = await caches.open(cacheNameFor(abs));
    const match = await cache.match(abs);
    if (match) cached += 1;
  }
  return { total: assets.length, cached, failed: 0 };
}

export async function cacheSetlistOffline(
  hymns: Hymn[],
  onProgress?: (done: number, total: number) => void,
): Promise<OfflineCacheResult> {
  const assets = collectSetlistAssets(hymns);
  if (typeof caches === 'undefined') {
    return { total: assets.length, cached: 0, failed: assets.length };
  }

  let cached = 0;
  let failed = 0;
  let done = 0;

  for (const rel of assets) {
    const abs = toAbsoluteUrl(rel);
    try {
      const cache = await caches.open(cacheNameFor(abs));
      const existing = await cache.match(abs);
      if (existing) {
        cached += 1;
      } else {
        const res = await fetch(abs);
        if (res.ok) {
          await cache.put(abs, res.clone());
          cached += 1;
        } else {
          failed += 1;
        }
      }
    } catch {
      failed += 1;
    }
    done += 1;
    onProgress?.(done, assets.length);
  }

  return { total: assets.length, cached, failed };
}
