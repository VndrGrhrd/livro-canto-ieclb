import type { HymnSource, IndexTab, ScoreLayout, ViewMode } from '../types.js';
import { moveSetlistItem } from '../setlist.js';

function readLS<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (raw === null) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function writeLS(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // ignore storage quota errors
  }
}

function detectInitialDark(): boolean {
  try {
    const saved = localStorage.getItem('lci:theme');
    if (saved === 'dark') return true;
    if (saved === 'light') return false;
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
  } catch {
    return false;
  }
}

class AppState {
  dark = $state(detectInitialDark());
  viewMode = $state<ViewMode>(readLS<ViewMode>('lci:viewMode', 'score'));
  scoreLayout = $state<ScoreLayout>(readLS<ScoreLayout>('lci:scoreLayout', 'single'));
  scoreZoom = $state<number>(readLS<number>('lci:scoreZoom', 100));
  chordFontSize = $state<number>(readLS<number>('lci:chordFontSize', 17));
  showChords = $state<boolean>(readLS<boolean>('lci:showChords', true));
  indexTab = $state<IndexTab>('numeric');
  searchQuery = $state('');
  selectedTheme = $state<string | null>(null);
  selectedSource = $state<HymnSource | null>(null);
  setlist = $state<string[]>(readLS<string[]>('lci:setlist', []));
  setlistNavActive = $state<boolean>(false);
  transposeMap = $state<Record<string, number>>(readLS<Record<string, number>>('lci:transpose', {}));
  setlistOpen = $state(false);
  shortcutsOpen = $state(false);

  toggleDark() {
    this.dark = !this.dark;
    document.documentElement.classList.toggle('dark', this.dark);
    try {
      localStorage.setItem('lci:theme', this.dark ? 'dark' : 'light');
    } catch {}
  }

  setViewMode(mode: ViewMode) {
    this.viewMode = mode;
    writeLS('lci:viewMode', mode);
  }

  cycleViewMode() {
    const order: ViewMode[] = ['score', 'chords', 'lyrics'];
    const next = order[(order.indexOf(this.viewMode) + 1) % order.length];
    this.setViewMode(next);
  }

  setScoreLayout(layout: ScoreLayout) {
    this.scoreLayout = layout;
    writeLS('lci:scoreLayout', layout);
  }

  setScoreZoom(zoom: number) {
    this.scoreZoom = Math.min(240, Math.max(60, zoom));
    writeLS('lci:scoreZoom', this.scoreZoom);
  }

  setChordFontSize(size: number) {
    this.chordFontSize = Math.min(28, Math.max(13, size));
    writeLS('lci:chordFontSize', this.chordFontSize);
  }

  toggleShowChords() {
    this.showChords = !this.showChords;
    writeLS('lci:showChords', this.showChords);
  }

  getTranspose(hymnId: string): number {
    return this.transposeMap[hymnId] ?? 0;
  }

  setTranspose(hymnId: string, semitones: number) {
    const normalized = ((semitones % 12) + 12) % 12;
    this.transposeMap = { ...this.transposeMap, [hymnId]: normalized };
    writeLS('lci:transpose', this.transposeMap);
  }

  isInSetlist(id: string): boolean {
    return this.setlist.includes(id);
  }

  toggleSetlist(id: string) {
    if (this.setlist.includes(id)) {
      this.setlist = this.setlist.filter((item) => item !== id);
    } else {
      this.setlist = [...this.setlist, id];
    }
    writeLS('lci:setlist', this.setlist);
  }

  replaceSetlist(ids: string[]) {
    this.setlist = ids;
    writeLS('lci:setlist', this.setlist);
  }

  moveSetlist(from: number, to: number) {
    this.setlist = moveSetlistItem(this.setlist, from, to);
    writeLS('lci:setlist', this.setlist);
  }

  clearSetlist() {
    this.setlist = [];
    this.setlistNavActive = false;
    writeLS('lci:setlist', this.setlist);
  }
}

export const appState = new AppState();
