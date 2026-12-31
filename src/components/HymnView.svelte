<script lang="ts">
  import type { Hymn, LyricsEntry } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import { navigateToHymn, navigateToIndex } from '../lib/router.svelte.js';
  import ScoreViewer from './ScoreViewer.svelte';
  import ChordViewer from './ChordViewer.svelte';
  import LyricsViewer from './LyricsViewer.svelte';
  import Icon from './Icon.svelte';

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

{#snippet hymnNav(position: 'top' | 'bottom')}
  <nav
    aria-label={position === 'top' ? 'Navegação entre hinos (topo)' : 'Navegação entre hinos'}
    class="grid grid-cols-[1fr_auto_1fr] items-center gap-2 {position === 'top'
      ? 'mb-5 border-b border-line pb-3 sm:mb-6'
      : 'mt-10 border-t border-line pt-5'}"
  >
    <div>
      <button
        type="button"
        disabled={!prevId}
        onclick={() => prevId && navigateToHymn(prevId)}
        class="btn -ml-2.5 h-9"
      >
        <Icon name="chevron-left" size={16} />
        Anterior
      </button>
    </div>

    <button type="button" onclick={navigateToIndex} class="btn btn-sm text-subtle">
      <Icon name="grid" size={14} />
      <span>Índice</span>
      <span class="kbd ml-1 hidden sm:inline-flex">Home</span>
    </button>

    <div class="flex justify-end">
      <button
        type="button"
        disabled={!nextId}
        onclick={() => nextId && navigateToHymn(nextId)}
        class="btn -mr-2.5 h-9"
      >
        Próximo
        <Icon name="chevron-right" size={16} />
      </button>
    </div>
  </nav>
{/snippet}

<section class="mx-auto max-w-6xl px-3 pt-3 pb-12 sm:px-5 sm:pt-4">
  {#if setlistPosition}
    <div class="notice mt-2 mb-3 py-2 text-[12.5px]">
      <span class="notice-dot bg-accent"></span>
      <span class="text-muted">
        <span class="font-semibold text-fg">Repertório do culto</span>
        <span class="mx-1.5 text-subtle">·</span>
        Hino <span class="font-mono font-semibold text-fg">{setlistPosition.index + 1}</span> de
        <span class="font-mono font-semibold text-fg">{setlistPosition.total}</span>
      </span>
      <button
        type="button"
        onclick={() => (appState.setlistNavActive = false)}
        class="text-link ml-auto text-[12.5px]"
      >
        Voltar à ordem do livro
      </button>
    </div>
  {/if}

  {@render hymnNav('top')}

  <header class="mb-6 flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between lg:gap-8">
    <div class="flex min-w-0 gap-4 sm:gap-6">
      <!-- Hymn number: the book's index, set like a running head -->
      <div class="flex shrink-0 flex-col items-start pt-1 sm:pt-0.5">
        <span class="eyebrow leading-none">LCI</span>
        <span
          class="mt-1.5 font-mono text-[30px] leading-none font-medium tracking-[-0.04em] text-gold tabular-nums sm:text-[38px]"
        >
          {hymn.lciNum}
        </span>
      </div>

      <div class="min-w-0 border-l border-line pl-4 sm:pl-6">
        <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
          <h1
            class="text-[24px] leading-[1.15] font-semibold tracking-[-0.025em] text-balance text-fg sm:text-[32px]"
          >
            {hymn.title}
          </h1>
          {#if hymn.version}
            <span class="badge-version">{hymn.version}</span>
          {/if}
        </div>

        <dl class="mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-[13px] leading-snug">
          {#if hymn.authors.lyrics}
            <div class="flex items-baseline gap-1.5">
              <dt class="eyebrow">Letra</dt>
              <dd class="text-muted">{hymn.authors.lyrics}</dd>
            </div>
          {/if}
          {#if hymn.authors.music && hymn.authors.music !== hymn.authors.lyrics}
            <div class="flex items-baseline gap-1.5">
              <dt class="eyebrow">Música</dt>
              <dd class="text-muted">{hymn.authors.music}</dd>
            </div>
          {/if}
          {#if hymn.authors.translation}
            <div class="flex items-baseline gap-1.5">
              <dt class="eyebrow">Tradução</dt>
              <dd class="text-muted">{hymn.authors.translation}</dd>
            </div>
          {/if}
          {#if hymn.authors.arrangement}
            <div class="flex items-baseline gap-1.5">
              <dt class="eyebrow">Arranjo</dt>
              <dd class="text-muted">{hymn.authors.arrangement}</dd>
            </div>
          {/if}
        </dl>

        {#if hymn.themes.length > 0}
          <div class="mt-3 flex flex-wrap gap-1.5">
            {#each hymn.themes as theme}
              <button type="button" onclick={() => pickTheme(theme)} class="chip">
                {theme}
              </button>
            {/each}
          </div>
        {/if}
      </div>
    </div>

    <div class="flex shrink-0 flex-wrap items-center gap-2">
      <div class="seg" role="group" aria-label="Modo de visualização">
        <button
          type="button"
          onclick={() => appState.setViewMode('score')}
          aria-pressed={appState.viewMode === 'score'}
          class="seg-item"
        >
          Partitura
        </button>
        <button
          type="button"
          onclick={() => appState.setViewMode('chords')}
          aria-pressed={appState.viewMode === 'chords'}
          class="seg-item"
        >
          Cifra
        </button>
        <button
          type="button"
          onclick={() => appState.setViewMode('lyrics')}
          aria-pressed={appState.viewMode === 'lyrics'}
          class="seg-item"
        >
          Letra
        </button>
      </div>

      <button
        type="button"
        onclick={() => appState.toggleSetlist(hymn.id)}
        aria-pressed={inSetlist}
        class="btn btn-soft h-[34px]"
      >
        <Icon name={inSetlist ? 'check' : 'plus'} size={15} stroke={2} />
        {inSetlist ? 'No Repertório' : 'Repertório'}
      </button>
    </div>
  </header>

  {#if appState.viewMode === 'score'}
    <ScoreViewer {hymn} />
  {:else if appState.viewMode === 'chords'}
    <ChordViewer {hymn} />
  {:else}
    <LyricsViewer {hymn} {lyricsEntry} />
  {/if}

  {@render hymnNav('bottom')}
</section>
