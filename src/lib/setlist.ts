export function serializeSetlist(ids: string[]): string {
  return ids.filter(Boolean).join(',');
}

export function parseSetlistParam(param: string | null | undefined, validIds?: Set<string>): string[] {
  if (!param) return [];
  const seen = new Set<string>();
  const out: string[] = [];
  for (const raw of param.split(',')) {
    const id = raw.trim();
    if (!id || seen.has(id)) continue;
    if (validIds && !validIds.has(id)) continue;
    seen.add(id);
    out.push(id);
  }
  return out;
}

export function moveSetlistItem(ids: string[], fromIndex: number, toIndex: number): string[] {
  if (
    fromIndex < 0 ||
    toIndex < 0 ||
    fromIndex >= ids.length ||
    toIndex >= ids.length ||
    fromIndex === toIndex
  ) {
    return ids.slice();
  }
  const next = ids.slice();
  const [moved] = next.splice(fromIndex, 1);
  next.splice(toIndex, 0, moved);
  return next;
}

export function buildSetlistShareUrl(baseHref: string, ids: string[]): string {
  const cleanBase = baseHref.split('#')[0].split('?')[0];
  const encoded = encodeURIComponent(serializeSetlist(ids));
  return `${cleanBase}#/?repertorio=${encoded}`;
}
