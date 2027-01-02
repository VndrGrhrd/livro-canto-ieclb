<script lang="ts">
  import type { Hymn, HymnSource, LyricsMap } from '../lib/types.js';
  import { filterAndRankHymns, normalizeText } from '../lib/search.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import Icon from './Icon.svelte';
  import { navigateToHymn } from '../lib/router.svelte.js';

  interface Props {
    hymns: Hymn[];
    themes: string[];
    lyricsMap: LyricsMap;
    lyricsLoaded: boolean;
  }

  let { hymns, themes, lyricsMap, lyricsLoaded }: Props = $props();

  const PAGE_SIZE = 20;
  let visibleCount = $state(PAGE_SIZE);

  const SOURCE_FILTERS: { id: HymnSource | null; label: string }[] = [
    { id: null, label: 'Todos' },
    { id: 'lci', label: 'LCI' },
    { id: 'hpd', label: 'HPD' },
    { id: 'ceg', label: 'CEG' },
    { id: 'congrenaje', label: 'CNJE' },
  ];

  const themeCounts = $derived.by(() => {
    const counts = new Map<string, number>();
    for (const h of hymns) {
      for (const t of h.themes) {
        counts.set(t, (counts.get(t) ?? 0) + 1);
      }
    }
    return counts;
  });

  const filteredResults = $derived.by(() => {
    const base = filterAndRankHymns(
      hymns,
      appState.searchQuery,
      appState.selectedTheme,
      lyricsMap,
      appState.selectedSource,
    );
    if (!appState.searchQuery.trim() && appState.indexTab === 'alpha') {
      return [...base].sort((a, b) =>
        a.hymn.title.localeCompare(b.hymn.title, 'pt-BR', { sensitivity: 'base' }),
      );
    }
    return base;
  });

  const visibleResults = $derived(filteredResults.slice(0, visibleCount));
  const remainingCount = $derived(Math.max(0, filteredResults.length - visibleResults.length));

  $effect(() => {
    void appState.searchQuery;
    void appState.selectedTheme;
    void appState.selectedSource;
    void appState.indexTab;
    visibleCount = PAGE_SIZE;
  });

  const alphaLetters = $derived.by(() => {
    const set = new Set<string>();
    for (const r of filteredResults) {
      const ch = normalizeText(r.hymn.title).charAt(0).toUpperCase();
      set.add(/[A-Z]/.test(ch) ? ch : '#');
    }
    return Array.from(set).sort();
  });

  function jumpToLetter(letter: string) {
    const idx = filteredResults.findIndex((r) => {
      const ch = normalizeText(r.hymn.title).charAt(0).toUpperCase();
      return (/[A-Z]/.test(ch) ? ch : '#') === letter;
    });
    if (idx === -1) return;
    const target = filteredResults[idx];
    if (idx >= visibleCount) {
      visibleCount = idx + PAGE_SIZE;
    }
    setTimeout(() => {
      document.getElementById(`hymn-row-${target.hymn.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 0);
  }

  function openHymn(id: string) {
    appState.setlistNavActive = false;
    navigateToHymn(id);
  }

  function formatAuthorLine(h: Hymn): string {
    const parts: string[] = [];
    if (h.authors.lyrics) parts.push(h.authors.lyrics);
    else if (h.authors.music) parts.push(h.authors.music);
    if (h.authors.arrangement) parts.push(`Arr: ${h.authors.arrangement}`);
    return parts.join(' • ');
  }

  function primaryNumberLabel(h: Hymn): string {
    if (h.lciNum !== null) return String(h.lciNum);
    if (h.hpdNums?.length) return `H${h.hpdNums[0]}`;
    if (h.cegPages?.length) return `C${h.cegPages[0]}`;
    if (h.congrenajePages?.length) return `CNJE`;
    return '•';
  }

  function rowCrossRefs(h: Hymn): string[] {
    const out: string[] = [];
    if (h.lciNum !== null) {
      if (h.hpdNums?.length) out.push(`HPD ${h.hpdNums[0]}`);
      if (h.cegPages?.length) out.push(`CEG p.${h.cegPages[0]}`);
      if (h.congrenajePages?.length) out.push(`CNJE ${h.congrenajePages[0]}`);
    } else if (h.hpdNums?.length) {
      out.push(`HPD ${h.hpdNums[0]}`);
      if (h.cegPages?.length) out.push(`CEG p.${h.cegPages[0]}`);
      if (h.congrenajePages?.length) out.push(`CNJE ${h.congrenajePages[0]}`);
    } else if (h.cegPages?.length) {
      out.push(`CEG p.${h.cegPages[0]}`);
    } else if (h.congrenajePages?.length) {
      out.push(`CNJE ${h.congrenajePages[0]}`);
    } else if (h.sources?.includes('wc3')) {
      out.push('CEG');
    }
    return out;
  }
</script>

<section class="mx-auto max-w-6xl px-3 pt-5 pb-12 sm:px-5 sm:pt-8">
  <div class="mb-3 flex flex-wrap items-center justify-between gap-3">
    <div class="seg max-w-full overflow-x-auto" role="group" aria-label="Organização do índice">
      <button
        type="button"
        onclick={() => (appState.indexTab = 'numeric')}
        aria-pressed={appState.indexTab === 'numeric'}
        class="seg-item"
      >
        Numérico <span class="hidden font-mono text-[11px] text-subtle sm:inline">1–641+</span>
      </button>
      <button
        type="button"
        onclick={() => (appState.indexTab = 'alpha')}
        aria-pressed={appState.indexTab === 'alpha'}
        class="seg-item"
      >
        Alfabético <span class="hidden font-mono text-[11px] text-subtle sm:inline">A–Z</span>
      </button>
      <button
        type="button"
        onclick={() => (appState.indexTab = 'themes')}
        aria-pressed={appState.indexTab === 'themes'}
        class="seg-item"
      >
        Temas <span class="font-mono text-[11px] text-subtle">{themes.length}</span>
      </button>
    </div>

    <div class="flex items-center gap-2 text-[12.5px] text-subtle">
      <span>
        <span class="font-mono font-semibold text-muted tabular-nums">{filteredResults.length}</span>
        hino{filteredResults.length === 1 ? '' : 's'}
      </span>
      {#if !lyricsLoaded}
        <span class="inline-flex items-center gap-1.5">
          <span class="h-1 w-1 animate-pulse rounded-full bg-accent"></span>
          carregando busca por letra…
        </span>
      {/if}
    </div>
  </div>

  <!-- Source filter bar -->
  <div class="mb-4 flex flex-wrap items-center gap-1" role="group" aria-label="Filtrar por hinário ou origem">
    {#each SOURCE_FILTERS as sf (sf.label)}
      <button
        type="button"
        onclick={() => (appState.selectedSource = sf.id)}
        aria-pressed={appState.selectedSource === sf.id}
        class="btn btn-sm {appState.selectedSource === sf.id ? '' : 'btn-soft'}"
      >
        {sf.label}
      </button>
    {/each}
  </div>

  {#if appState.selectedTheme}
    <div class="notice mb-4 py-2">
      <span class="notice-dot bg-accent"></span>
      <span class="text-muted">
        Tema <span class="mx-1 text-subtle">·</span>
        <strong class="font-semibold text-fg">{appState.selectedTheme}</strong>
      </span>
      <button
        type="button"
        onclick={() => (appState.selectedTheme = null)}
        class="btn btn-sm ml-auto -mr-1"
      >
        Limpar filtro
        <Icon name="x" size={13} />
      </button>
    </div>
  {/if}

  {#if appState.indexTab === 'themes' && !appState.selectedTheme && !appState.searchQuery.trim()}
    <div class="surface grid grid-cols-1 gap-0.5 p-1.5 sm:grid-cols-2 lg:grid-cols-3">
      {#each themes as theme}
        <button
          type="button"
          onclick={() => {
            appState.selectedTheme = theme;
            appState.indexTab = 'numeric';
          }}
          class="group flex items-center justify-between rounded-[9px] px-3 py-2.5 text-left text-[14px] transition-colors hover:bg-surface-2"
        >
          <span class="font-medium text-fg-soft group-hover:text-fg">{theme}</span>
          <span class="ml-2 shrink-0 font-mono text-[12px] text-subtle tabular-nums group-hover:text-gold">
            {themeCounts.get(theme) ?? 0}
          </span>
        </button>
      {/each}
    </div>
  {:else}
    {#if !appState.searchQuery.trim() && appState.indexTab === 'alpha'}
      <div class="mb-3 flex flex-wrap gap-1">
        {#each alphaLetters as letter}
          <button
            type="button"
            onclick={() => jumpToLetter(letter)}
            class="btn btn-sm btn-soft btn-icon text-[12px] font-semibold"
          >
            {letter}
          </button>
        {/each}
      </div>
    {/if}

    {#if filteredResults.length === 0}
      <div class="surface p-10 text-center text-[14px] text-muted">
        Nenhum hino encontrado para <strong class="font-semibold text-fg">"{appState.searchQuery}"</strong>.
      </div>
    {:else}
      <ul class="surface divide-y divide-line overflow-hidden">
        {#each visibleResults as { hymn, matchedSnippet } (hymn.id)}
          {@const refs = rowCrossRefs(hymn)}
          {@const vCount = hymn.chordVersions?.length ?? 1}
          <li
            id="hymn-row-{hymn.id}"
            class="group flex scroll-mt-20 items-center gap-2 px-2 transition-colors hover:bg-surface-2/70 sm:px-3"
          >
            <button
              type="button"
              onclick={() => openHymn(hymn.id)}
              class="flex min-w-0 flex-1 items-start gap-3 rounded-lg py-3 pl-1 text-left sm:gap-4"
            >
              <span
                class="mt-[3px] w-11 shrink-0 text-right font-mono text-[12.5px] font-medium text-subtle tabular-nums transition-colors group-hover:text-gold sm:w-12"
              >
                {primaryNumberLabel(hymn)}
              </span>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span class="text-[15px] leading-snug font-medium tracking-[-0.005em] text-fg">{hymn.title}</span>
                  {#if hymn.version}
                    <span class="badge-version">{hymn.version}</span>
                  {/if}
                  {#if hymn.key}
                    <span class="badge-key">{hymn.key}</span>
                  {/if}
                  {#if vCount > 1}
                    <span class="rounded-md bg-accent/12 px-1.5 py-0.5 text-[10.5px] font-semibold text-accent-text">
                      {vCount} versões
                    </span>
                  {/if}
                  {#each refs as ref}
                    <span class="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-[10.5px] text-subtle">
                      {ref}
                    </span>
                  {/each}
                  {#if hymn.pageCount > 1}
                    <span class="text-[11px] text-subtle">{hymn.pageCount} págs</span>
                  {/if}
                </div>

                {#if formatAuthorLine(hymn)}
                  <p class="mt-0.5 truncate text-[12.5px] text-muted">
                    {formatAuthorLine(hymn)}
                  </p>
                {/if}

                {#if matchedSnippet}
                  <p class="mt-1 truncate text-[12.5px] text-accent-text italic">
                    “{matchedSnippet}”
                  </p>
                {/if}

                {#if hymn.themes.length > 0}
                  <p class="mt-1 truncate text-[11.5px] text-subtle">
                    {hymn.themes.slice(0, 3).join(' · ')}
                  </p>
                {/if}
              </div>
            </button>

            <button
              type="button"
              onclick={() => appState.toggleSetlist(hymn.id)}
              title={appState.isInSetlist(hymn.id) ? 'Remover do repertório' : 'Adicionar ao repertório'}
              aria-label={appState.isInSetlist(hymn.id) ? 'Remover do repertório' : 'Adicionar ao repertório'}
              aria-pressed={appState.isInSetlist(hymn.id)}
              class="btn btn-icon shrink-0 rounded-full {appState.isInSetlist(hymn.id)
                ? ''
                : 'text-subtle sm:opacity-60 sm:group-hover:opacity-100 sm:focus-visible:opacity-100'}"
            >
              <Icon name={appState.isInSetlist(hymn.id) ? 'check' : 'plus'} size={16} stroke={2} />
            </button>
          </li>
        {/each}
      </ul>

      {#if remainingCount > 0}
        <div class="mt-4 flex flex-wrap items-center justify-center gap-2 text-[12.5px]">
          <button
            type="button"
            onclick={() => (visibleCount += PAGE_SIZE)}
            class="btn btn-soft h-9 px-4"
          >
            Mostrar mais {Math.min(PAGE_SIZE, remainingCount)}
          </button>
          <button
            type="button"
            onclick={() => (visibleCount = filteredResults.length)}
            class="btn h-9 text-subtle"
          >
            Mostrar todos ({filteredResults.length})
          </button>
          <span class="ml-1 font-mono text-[11.5px] text-subtle tabular-nums">
            {visibleResults.length} / {filteredResults.length}
          </span>
        </div>
      {/if}
    {/if}
  {/if}
</section>
