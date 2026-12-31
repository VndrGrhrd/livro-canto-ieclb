<script lang="ts">
  import type { Hymn, LyricsEntry } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import { navigateToHymn, navigateToIndex } from '../lib/router.svelte.js';
  import ScoreViewer from './ScoreViewer.svelte';
  import ChordViewer from './ChordViewer.svelte';
  import LyricsViewer from './LyricsViewer.svelte';

  interface Props {
    hymn: Hymn;
    lyricsEntry: LyricsEntry | undefined;
    prevId: string | null;
    nextId: string | null;
    setlistPosition: { index: number; total: number } | null;
  }

  let { hymn, lyricsEntry, prevId, nextId, setlistPosition }: Props = $props();

  const inSetlist = $derived(appState.isInSetlist(hymn.id));

  function pickTheme(theme: string) {
    appState.selectedTheme = theme;
    appState.indexTab = 'numeric';
    navigateToIndex();
  }
</script>

<section class="mx-auto max-w-6xl px-3 py-4 sm:px-4">
  {#if setlistPosition}
    <div class="mb-3 flex items-center justify-between rounded-lg border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs text-sky-900 dark:border-sky-900 dark:bg-sky-950/60 dark:text-sky-200">
      <span>
        Modo <strong>Repertório do Culto</strong> — Hino {setlistPosition.index + 1} de {setlistPosition.total}
      </span>
      <button
        type="button"
        onclick={() => (appState.setlistNavActive = false)}
        class="underline hover:opacity-80"
      >
        Voltar à ordem do livro
      </button>
    </div>
  {/if}

  <div class="mb-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <div class="flex flex-wrap items-center gap-2">
          <span class="rounded-md bg-[#1e3a5f] px-2 py-0.5 font-mono text-sm font-bold text-white">
            LCI {hymn.lciNum}
          </span>
          <h1 class="text-xl font-bold text-slate-900 sm:text-2xl dark:text-slate-100">
            {hymn.title}
          </h1>
          {#if hymn.version}
            <span class="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
              {hymn.version}
            </span>
          {/if}
        </div>

        <div class="mt-1.5 flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-slate-500 dark:text-slate-400">
          {#if hymn.authors.lyrics}
            <span><strong>Letra:</strong> {hymn.authors.lyrics}</span>
          {/if}
          {#if hymn.authors.music && hymn.authors.music !== hymn.authors.lyrics}
            <span><strong>Música:</strong> {hymn.authors.music}</span>
          {/if}
          {#if hymn.authors.translation}
            <span><strong>Tradução:</strong> {hymn.authors.translation}</span>
          {/if}
          {#if hymn.authors.arrangement}
            <span><strong>Arranjo:</strong> {hymn.authors.arrangement}</span>
          {/if}
        </div>

        {#if hymn.themes.length > 0}
          <div class="mt-2 flex flex-wrap gap-1.5">
            {#each hymn.themes as theme}
              <button
                type="button"
                onclick={() => pickTheme(theme)}
                class="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs text-slate-700 hover:bg-sky-100 hover:text-sky-800 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-sky-900/60 dark:hover:text-sky-200"
              >
                {theme}
              </button>
            {/each}
          </div>
        {/if}
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onclick={() => appState.toggleSetlist(hymn.id)}
          class="rounded-lg border px-3 py-1.5 text-xs font-semibold transition {inSetlist
            ? 'border-sky-600 bg-sky-600 text-white hover:bg-sky-700'
            : 'border-slate-300 text-slate-700 hover:border-sky-500 hover:text-sky-700 dark:border-slate-700 dark:text-slate-200'}"
        >
          {inSetlist ? '✓ No Repertório' : '+ Repertório'}
        </button>

        <div class="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-700 dark:bg-slate-800">
          <button
            type="button"
            onclick={() => appState.setViewMode('score')}
            class="rounded-md px-3 py-1 text-xs font-semibold transition {appState.viewMode === 'score'
              ? 'bg-[#1e3a5f] text-white'
              : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'}"
          >
            Partitura
          </button>
          <button
            type="button"
            onclick={() => appState.setViewMode('chords')}
            class="rounded-md px-3 py-1 text-xs font-semibold transition {appState.viewMode === 'chords'
              ? 'bg-[#1e3a5f] text-white'
              : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'}"
          >
            Cifra
          </button>
          <button
            type="button"
            onclick={() => appState.setViewMode('lyrics')}
            class="rounded-md px-3 py-1 text-xs font-semibold transition {appState.viewMode === 'lyrics'
              ? 'bg-[#1e3a5f] text-white'
              : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'}"
          >
            Letra
          </button>
        </div>
      </div>
    </div>
  </div>

  {#if appState.viewMode === 'score'}
    <ScoreViewer {hymn} />
  {:else if appState.viewMode === 'chords'}
    <ChordViewer {hymn} />
  {:else}
    <LyricsViewer {hymn} {lyricsEntry} />
  {/if}

  <nav class="mt-6 flex items-center justify-between border-t border-slate-200 pt-4 text-sm dark:border-slate-800">
    <button
      type="button"
      disabled={!prevId}
      onclick={() => prevId && navigateToHymn(prevId)}
      class="rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
    >
      ← Anterior
    </button>

    <button
      type="button"
      onclick={navigateToIndex}
      class="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
    >
      ↑ Voltar ao Índice (Home)
    </button>

    <button
      type="button"
      disabled={!nextId}
      onclick={() => nextId && navigateToHymn(nextId)}
      class="rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
    >
      Próximo →
    </button>
  </nav>
</section>
