import type { Route } from './types.js';

export function parseHashRoute(hash: string): { route: Route; setlistParam: string | null } {
  const cleaned = hash.replace(/^#/, '') || '/';
  const [pathPart, queryPart] = cleaned.split('?');
  const params = new URLSearchParams(queryPart ?? '');
  const setlistParam = params.get('repertorio');

  const match = pathPart.match(/^\/lci\/([^/]+)\/?$/);
  if (match) {
    return {
      route: { name: 'hymn', id: decodeURIComponent(match[1]) },
      setlistParam,
    };
  }
  return { route: { name: 'index' }, setlistParam };
}

export function navigateToIndex(): void {
  if (window.location.hash !== '#/' && window.location.hash !== '') {
    window.location.hash = '#/';
  } else {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
}

export function navigateToHymn(id: string): void {
  window.location.hash = `#/lci/${encodeURIComponent(id)}`;
  window.scrollTo({ top: 0, behavior: 'instant' });
}
