<script lang="ts">
  import type { ChordVersion, Hymn, LyricsEntry } from '../lib/types.js';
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

  const versions = $derived.by<ChordVersion[]>(() => {
    if (hymn.chordVersions && hymn.chordVersions.length > 0) {
      return hymn.chordVersions;
    }
    return [
      {
        id: 'default',
        label: hymn.lciNum !== null ? 'LCI (Original)' : 'Padrão',
        source: hymn.lciNum !== null ? 'lci' : 'hpd',
        file: hymn.chordFile,
        key: hymn.key,
        status: hymn.chordStatus,
        scoreFiles: hymn.scores,
      },
    ];
  });

  let selectedVersionId = $state<string>('');
  let versionMenuOpen = $state(false);
  let versionMenuRef = $state<HTMLDivElement | null>(null);

  $effect(() => {
    // Default to the first version whenever the user navigates to a different hymn
    void hymn.id;
    selectedVersionId = versions[0]?.id ?? '';
    versionMenuOpen = false;
  });

  $effect(() => {
    if (!versionMenuOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      if (versionMenuRef && !versionMenuRef.contains(e.target as Node)) {
        versionMenuOpen = false;
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') versionMenuOpen = false;
    };
    window.addEventListener('mousedown', onPointerDown);
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('mousedown', onPointerDown);
      window.removeEventListener('keydown', onKeyDown);
    };
  });

  function selectVersion(id: string) {
    selectedVersionId = id;
    versionMenuOpen = false;
  }

  const activeVersion = $derived(
    versions.find((v) => v.id === selectedVersionId) ?? versions[0],
  );

  const transposeKey = $derived(
    activeVersion && activeVersion.id !== versions[0]?.id
      ? `${hymn.id}:${activeVersion.id}`
      : hymn.id,
  );

  const primaryIndex = $derived.by(() => {
    if (hymn.lciNum !== null) return { label: 'LCI', value: String(hymn.lciNum) };
    if (hymn.hpdNums?.length) return { label: 'HPD', value: String(hymn.hpdNums[0]) };
    if (hymn.cegPages?.length) return { label: 'CEG', value: `p.${hymn.cegPages[0]}` };
    if (hymn.congrenajePages?.length) return { label: 'CNJE', value: String(hymn.congrenajePages[0]) };
    return { label: 'REF', value: '•' };
  });

  const crossRefBadges = $derived.by(() => {
    const badges: string[] = [];
    if (hymn.lciNum !== null) {
      for (const n of hymn.hpdNums ?? []) badges.push(`HPD ${n}`);
      for (const p of hymn.cegPages ?? []) badges.push(`CEG p.${p}`);
      for (const p of hymn.congrenajePages ?? []) badges.push(`CNJE ${p}`);
    } else {
      const skipHpd = primaryIndex.label === 'HPD' ? hymn.hpdNums?.[0] : null;
      for (const n of hymn.hpdNums ?? []) {
        if (n !== skipHpd) badges.push(`HPD ${n}`);
      }
      const skipCeg = primaryIndex.label === 'CEG' ? hymn.cegPages?.[0] : null;
      for (const p of hymn.cegPages ?? []) {
        if (p !== skipCeg) badges.push(`CEG p.${p}`);
      }
      const skipCong = primaryIndex.label === 'CNJE' ? hymn.congrenajePages?.[0] : null;
      for (const p of hymn.congrenajePages ?? []) {
        if (p !== skipCong) badges.push(`CNJE ${p}`);
      }
    }
    return badges;
  });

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
      <!-- Primary hymn index -->
      <div class="flex shrink-0 flex-col items-start pt-1 sm:pt-0.5">
        <span class="eyebrow leading-none">{primaryIndex.label}</span>
        <span
          class="mt-1.5 font-mono text-[30px] leading-none font-medium tracking-[-0.04em] text-gold tabular-nums sm:text-[38px]"
        >
          {primaryIndex.value}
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

        {#if crossRefBadges.length > 0}
          <div class="mt-2 flex flex-wrap items-center gap-1.5">
            {#each crossRefBadges as b}
              <span class="rounded-md bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] font-medium text-muted">
                {b}
              </span>
            {/each}
          </div>
        {/if}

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

      {#if versions.length > 1 && appState.viewMode !== 'lyrics'}
        <div class="relative" bind:this={versionMenuRef}>
          <button
            type="button"
            onclick={() => (versionMenuOpen = !versionMenuOpen)}
            aria-haspopup="listbox"
            aria-expanded={versionMenuOpen}
            aria-label="Selecionar versão da cifra e partitura"
            class="btn btn-soft h-[34px] gap-2 px-3"
          >
            <span class="max-w-[180px] truncate sm:max-w-[220px]">
              {activeVersion?.label ?? 'Versão'}
            </span>
            {#if activeVersion?.key}
              <span class="font-mono text-[11.5px] font-semibold text-gold">{activeVersion.key}</span>
            {/if}
            <Icon
              name="chevron-down"
              size={14}
              class="text-subtle transition-transform duration-150 {versionMenuOpen ? 'rotate-180' : ''}"
            />
          </button>

          {#if versionMenuOpen}
            <div
              role="listbox"
              aria-label="Versões disponíveis"
              class="absolute right-0 z-30 mt-1.5 min-w-[240px] rounded-xl bg-surface p-1 shadow-[var(--shadow-pop)]"
            >
              {#each versions as v (v.id)}
                {@const isActive = v.id === activeVersion?.id}
                <button
                  type="button"
                  role="option"
                  aria-selected={isActive}
                  onclick={() => selectVersion(v.id)}
                  class="flex w-full items-center justify-between gap-3 rounded-lg px-2.5 py-2 text-left text-[13px] transition-colors {isActive
                    ? 'bg-surface-2 text-fg'
                    : 'text-muted hover:bg-surface-2/70 hover:text-fg'}"
                >
                  <div class="min-w-0 flex-1">
                    <div class="flex items-center gap-1.5">
                      <span class="truncate font-medium">{v.label}</span>
                    </div>
                    {#if v.status === 'reviewed' || v.status === 'approved'}
                      <span class="mt-0.5 block text-[11px] font-medium text-success">
                        {v.status === 'reviewed' ? 'Revisada' : 'Aprovada'}
                      </span>
                    {:else if v.status === 'draft'}
                      <span class="mt-0.5 block text-[11px] text-subtle">Rascunho — em revisão</span>
                    {/if}
                  </div>
                  <div class="flex shrink-0 items-center gap-2">
                    {#if v.key}
                      <span class="badge-key">{v.key}</span>
                    {/if}
                    <span class="flex w-4 justify-center text-accent-text">
                      {#if isActive}
                        <Icon name="check" size={14} stroke={2.2} />
                      {/if}
                    </span>
                  </div>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
    </div>
  </header>

  {#if appState.viewMode === 'score'}
    <ScoreViewer {hymn} scoreFiles={activeVersion?.scoreFiles} />
  {:else if appState.viewMode === 'chords'}
    <ChordViewer
      {hymn}
      chordFile={activeVersion?.file}
      chordKey={activeVersion?.key}
      versionStatus={activeVersion?.status}
      {transposeKey}
    />
  {:else}
    <LyricsViewer {hymn} {lyricsEntry} />
  {/if}

  {@render hymnNav('bottom')}
</section>
