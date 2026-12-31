<script lang="ts">
  import type { Hymn, LyricsMap } from '../lib/types.js';
  import { filterAndRankHymns, normalizeText } from '../lib/search.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import { navigateToHymn } from '../lib/router.svelte.js';

  interface Props {
    hymns: Hymn[];
    themes: string[];
    lyricsMap: LyricsMap;
    lyricsLoaded: boolean;
  }

  let { hymns, themes, lyricsMap, lyricsLoaded }: Props = $props();

  const CENTURIES = [
    { label: '1–100', start: 1 },
    { label: '101–200', start: 101 },
    { label: '201–300', start: 201 },
    { label: '301–400', start: 301 },
    { label: '401–500', start: 401 },
    { label: '501–600', start: 501 },
    { label: '601–641', start: 601 },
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
    const base = filterAndRankHymns(hymns, appState.searchQuery, appState.selectedTheme, lyricsMap);
    if (!appState.searchQuery.trim() && appState.indexTab === 'alpha') {
      return [...base].sort((a, b) =>
        a.hymn.title.localeCompare(b.hymn.title, 'pt-BR', { sensitivity: 'base' }),
      );
    }
    return base;
  });

  const alphaLetters = $derived.by(() => {
    const set = new Set<string>();
    for (const r of filteredResults) {
      const ch = normalizeText(r.hymn.title).charAt(0).toUpperCase();
      set.add(/[A-Z]/.test(ch) ? ch : '#');
    }
    return Array.from(set).sort();
  });

  function jumpToCentury(startNum: number) {
    const target = filteredResults.find((r) => r.hymn.lciNum >= startNum);
    if (!target) return;
    document.getElementById(`hymn-row-${target.hymn.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function jumpToLetter(letter: string) {
    const target = filteredResults.find((r) => {
      const ch = normalizeText(r.hymn.title).charAt(0).toUpperCase();
      return (/[A-Z]/.test(ch) ? ch : '#') === letter;
    });
    if (!target) return;
    document.getElementById(`hymn-row-${target.hymn.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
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
</script>

<section class="mx-auto max-w-6xl px-3 py-4 sm:px-4">
  <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
    <div class="inline-flex rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
      <button
        type="button"
        onclick={() => (appState.indexTab = 'numeric')}
        class="rounded-md px-3 py-1.5 text-sm font-medium transition {appState.indexTab === 'numeric'
          ? 'bg-[#1e3a5f] text-white'
          : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'}"
      >
        Numérico (1–641)
      </button>
      <button
        type="button"
        onclick={() => (appState.indexTab = 'alpha')}
        class="rounded-md px-3 py-1.5 text-sm font-medium transition {appState.indexTab === 'alpha'
          ? 'bg-[#1e3a5f] text-white'
          : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'}"
      >
        Alfabético (A–Z)
      </button>
      <button
        type="button"
        onclick={() => (appState.indexTab = 'themes')}
        class="rounded-md px-3 py-1.5 text-sm font-medium transition {appState.indexTab === 'themes'
          ? 'bg-[#1e3a5f] text-white'
          : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'}"
      >
        Temas ({themes.length})
      </button>
    </div>

    <div class="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
      <span>{filteredResults.length} hino{filteredResults.length === 1 ? '' : 's'}</span>
      {#if !lyricsLoaded}
        <span>• carregando busca por letra…</span>
      {/if}
    </div>
  </div>

  {#if appState.selectedTheme}
    <div class="mb-4 flex items-center gap-2 rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-900 dark:border-sky-900 dark:bg-sky-950/60 dark:text-sky-200">
      <span>Tema selecionado: <strong>{appState.selectedTheme}</strong></span>
      <button
        type="button"
        onclick={() => (appState.selectedTheme = null)}
        class="ml-auto rounded bg-sky-200/70 px-2 py-0.5 text-xs font-medium hover:bg-sky-200 dark:bg-sky-900 dark:hover:bg-sky-800"
      >
        Limpar filtro ✕
      </button>
    </div>
  {/if}

  {#if appState.indexTab === 'themes' && !appState.selectedTheme && !appState.searchQuery.trim()}
    <div class="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
      {#each themes as theme}
        <button
          type="button"
          onclick={() => {
            appState.selectedTheme = theme;
            appState.indexTab = 'numeric';
          }}
          class="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-left text-sm hover:border-sky-400 hover:bg-sky-50/50 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-sky-600 dark:hover:bg-slate-800/80"
        >
          <span class="font-medium text-slate-800 dark:text-slate-100">{theme}</span>
          <span class="ml-2 shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            {themeCounts.get(theme) ?? 0}
          </span>
        </button>
      {/each}
    </div>
  {:else}
    {#if !appState.searchQuery.trim() && appState.indexTab === 'numeric'}
      <div class="mb-3 flex flex-wrap gap-1.5">
        {#each CENTURIES as c}
          <button
            type="button"
            onclick={() => jumpToCentury(c.start)}
            class="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-sky-400 hover:text-sky-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-sky-500"
          >
            {c.label}
          </button>
        {/each}
      </div>
    {:else if !appState.searchQuery.trim() && appState.indexTab === 'alpha'}
      <div class="mb-3 flex flex-wrap gap-1">
        {#each alphaLetters as letter}
          <button
            type="button"
            onclick={() => jumpToLetter(letter)}
            class="h-7 w-7 rounded-md border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:border-sky-400 hover:text-sky-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:border-sky-500"
          >
            {letter}
          </button>
        {/each}
      </div>
    {/if}

    {#if filteredResults.length === 0}
      <div class="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
        Nenhum hino encontrado para <strong>"{appState.searchQuery}"</strong>.
      </div>
    {:else}
      <ul class="divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
        {#each filteredResults as { hymn, matchedSnippet } (hymn.id)}
          <li
            id="hymn-row-{hymn.id}"
            class="flex scroll-mt-16 items-center gap-2 px-3 py-2.5 hover:bg-slate-50 sm:px-4 dark:hover:bg-slate-800/60"
          >
            <button
              type="button"
              onclick={() => openHymn(hymn.id)}
              class="flex min-w-0 flex-1 items-start gap-3 text-left"
            >
              <span class="mt-0.5 inline-flex w-14 shrink-0 justify-center rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-xs font-bold text-[#1e3a5f] dark:bg-slate-800 dark:text-sky-300">
                {hymn.lciNum}
              </span>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span class="font-medium text-slate-900 dark:text-slate-100">{hymn.title}</span>
                  {#if hymn.version}
                    <span class="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">
                      {hymn.version}
                    </span>
                  {/if}
                  {#if hymn.key}
                    <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                      {hymn.key}
                    </span>
                  {/if}
                  {#if hymn.pageCount > 1}
                    <span class="text-[11px] text-slate-400 dark:text-slate-500">{hymn.pageCount} págs</span>
                  {/if}
                </div>

                {#if formatAuthorLine(hymn)}
                  <p class="truncate text-xs text-slate-500 dark:text-slate-400">
                    {formatAuthorLine(hymn)}
                  </p>
                {/if}

                {#if matchedSnippet}
                  <p class="mt-0.5 truncate text-xs italic text-sky-700 dark:text-sky-300">
                    “{matchedSnippet}”
                  </p>
                {/if}

                {#if hymn.themes.length > 0}
                  <div class="mt-1 flex flex-wrap gap-1">
                    {#each hymn.themes.slice(0, 3) as t}
                      <span class="rounded bg-slate-100 px-1.5 py-0.2 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                        {t}
                      </span>
                    {/each}
                  </div>
                {/if}
              </div>
            </button>

            <button
              type="button"
              onclick={() => appState.toggleSetlist(hymn.id)}
              title={appState.isInSetlist(hymn.id) ? 'Remover do repertório' : 'Adicionar ao repertório'}
              aria-label={appState.isInSetlist(hymn.id) ? 'Remover do repertório' : 'Adicionar ao repertório'}
              class="shrink-0 rounded-lg border px-2.5 py-1 text-xs font-semibold transition {appState.isInSetlist(hymn.id)
                ? 'border-sky-600 bg-sky-600 text-white hover:bg-sky-700'
                : 'border-slate-300 text-slate-600 hover:border-sky-500 hover:text-sky-600 dark:border-slate-700 dark:text-slate-300'}"
            >
              {appState.isInSetlist(hymn.id) ? '✓' : '+'}
            </button>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}
</section>
