<script lang="ts">
  import { onMount } from 'svelte';
  import type { CatalogData, Hymn, LyricsMap, Route } from './lib/types.js';
  import { appState } from './lib/stores/app.svelte.js';
  import { navigateToHymn, navigateToIndex, parseHashRoute } from './lib/router.svelte.js';
  import { parseSetlistParam } from './lib/setlist.js';
  import { attachGlobalShortcuts } from './lib/shortcuts.js';
  import Navbar from './components/Navbar.svelte';
  import IndexView from './components/IndexView.svelte';
  import HymnView from './components/HymnView.svelte';
  import SetlistDrawer from './components/SetlistDrawer.svelte';
  import ShortcutsModal from './components/ShortcutsModal.svelte';

  let catalog = $state<CatalogData | null>(null);
  let lyricsMap = $state<LyricsMap>({});
  let lyricsLoaded = $state(false);
  let loadError = $state<string | null>(null);
  let route = $state<Route>({ name: 'index' });
  let pendingSharedSetlist = $state<string[] | null>(null);
  let searchInput = $state<HTMLInputElement | null>(null);

  const hymnMap = $derived.by(() => {
    const map = new Map<string, Hymn>();
    if (catalog) {
      for (const h of catalog.hymns) map.set(h.id, h);
    }
    return map;
  });

  const activeHymn = $derived(
    route.name === 'hymn' ? hymnMap.get(route.id) ?? null : null,
  );

  const navContext = $derived.by(() => {
    if (!activeHymn || !catalog) {
      return { prevId: null as string | null, nextId: null as string | null, setlistPos: null as { index: number; total: number } | null };
    }
    if (appState.setlistNavActive && appState.setlist.length > 0) {
      const idx = appState.setlist.indexOf(activeHymn.id);
      if (idx !== -1) {
        return {
          prevId: idx > 0 ? appState.setlist[idx - 1] : null,
          nextId: idx < appState.setlist.length - 1 ? appState.setlist[idx + 1] : null,
          setlistPos: { index: idx, total: appState.setlist.length },
        };
      }
    }
    const idx = catalog.hymns.findIndex((h) => h.id === activeHymn.id);
    return {
      prevId: idx > 0 ? catalog.hymns[idx - 1].id : null,
      nextId: idx >= 0 && idx < catalog.hymns.length - 1 ? catalog.hymns[idx + 1].id : null,
      setlistPos: null,
    };
  });

  function syncRouteFromHash() {
    const parsed = parseHashRoute(window.location.hash);
    route = parsed.route;
    if (parsed.setlistParam && catalog) {
      const validIds = new Set(catalog.hymns.map((h) => h.id));
      const imported = parseSetlistParam(parsed.setlistParam, validIds);
      if (imported.length > 0) {
        pendingSharedSetlist = imported;
      }
    }
  }

  function acceptSharedSetlist() {
    if (!pendingSharedSetlist) return;
    appState.replaceSetlist(pendingSharedSetlist);
    appState.setlistOpen = true;
    pendingSharedSetlist = null;
    window.location.hash = '#/';
  }

  onMount(() => {
    document.documentElement.classList.toggle('dark', appState.dark);

    const onHashChange = () => syncRouteFromHash();
    window.addEventListener('hashchange', onHashChange);

    const detachShortcuts = attachGlobalShortcuts({
      goHome: () => navigateToIndex(),
      focusSearch: () => {
        if (route.name !== 'index') navigateToIndex();
        setTimeout(() => searchInput?.focus(), 0);
      },
      escape: () => {
        if (appState.shortcutsOpen) {
          appState.shortcutsOpen = false;
        } else if (appState.setlistOpen) {
          appState.setlistOpen = false;
        } else if (appState.searchQuery) {
          appState.searchQuery = '';
        }
      },
      prevHymn: () => {
        if (navContext.prevId) navigateToHymn(navContext.prevId);
      },
      nextHymn: () => {
        if (navContext.nextId) navigateToHymn(navContext.nextId);
      },
      cycleViewMode: () => appState.cycleViewMode(),
      setViewMode: (m) => appState.setViewMode(m),
      toggleDark: () => appState.toggleDark(),
      toggleFullscreen: () => {
        if (!document.fullscreenElement) {
          document.documentElement.requestFullscreen?.().catch(() => {});
        } else {
          document.exitFullscreen?.().catch(() => {});
        }
      },
      zoomIn: () => {
        if (appState.viewMode === 'score') appState.setScoreZoom(appState.scoreZoom + 15);
        else appState.setChordFontSize(appState.chordFontSize + 1);
      },
      zoomOut: () => {
        if (appState.viewMode === 'score') appState.setScoreZoom(appState.scoreZoom - 15);
        else appState.setChordFontSize(appState.chordFontSize - 1);
      },
      toggleHelp: () => (appState.shortcutsOpen = !appState.shortcutsOpen),
    });

    // Load catalog immediately, then lyrics in background
    fetch('data/catalog.json')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<CatalogData>;
      })
      .then((data) => {
        catalog = data;
        syncRouteFromHash();
      })
      .catch((err) => {
        loadError = `Não foi possível carregar o catálogo (${String(err)}).`;
      });

    fetch('data/lyrics.json')
      .then((res) => (res.ok ? (res.json() as Promise<LyricsMap>) : {}))
      .then((data) => {
        lyricsMap = data;
        lyricsLoaded = true;
      })
      .catch(() => {
        lyricsLoaded = true;
      });

    return () => {
      window.removeEventListener('hashchange', onHashChange);
      detachShortcuts();
    };
  });
</script>

<div class="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
  <Navbar bind:searchInput isHymnPage={route.name === 'hymn'} />

  {#if pendingSharedSetlist}
    <div class="mx-auto mt-3 max-w-6xl px-3 sm:px-4">
      <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200">
        <span>Link de repertório recebido com <strong>{pendingSharedSetlist.length}</strong> hinos. Deseja carregar?</span>
        <div class="flex gap-2">
          <button
            type="button"
            onclick={acceptSharedSetlist}
            class="rounded-md bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
          >
            Carregar repertório
          </button>
          <button
            type="button"
            onclick={() => (pendingSharedSetlist = null)}
            class="rounded-md border border-emerald-400 px-2.5 py-1 text-xs hover:bg-emerald-100 dark:hover:bg-emerald-900"
          >
            Ignorar
          </button>
        </div>
      </div>
    </div>
  {/if}

  <main>
    {#if loadError}
      <div class="mx-auto max-w-xl p-8 text-center text-rose-600 dark:text-rose-400">
        {loadError}
      </div>
    {:else if !catalog}
      <div class="mx-auto max-w-xl p-12 text-center text-sm text-slate-500">
        Carregando Livro de Canto da IECLB…
      </div>
    {:else if route.name === 'hymn' && activeHymn}
      <HymnView
        hymn={activeHymn}
        lyricsEntry={lyricsMap[String(activeHymn.lciNum)]}
        prevId={navContext.prevId}
        nextId={navContext.nextId}
        setlistPosition={navContext.setlistPos}
      />
    {:else if route.name === 'hymn' && !activeHymn}
      <div class="mx-auto max-w-xl p-12 text-center">
        <p class="text-slate-600 dark:text-slate-400">Hino não encontrado.</p>
        <button
          type="button"
          onclick={navigateToIndex}
          class="mt-3 rounded-lg bg-[#1e3a5f] px-4 py-2 text-sm font-semibold text-white"
        >
          Voltar ao Índice
        </button>
      </div>
    {:else}
      <IndexView
        hymns={catalog.hymns}
        themes={catalog.themes}
        {lyricsMap}
        {lyricsLoaded}
      />
    {/if}
  </main>

  <SetlistDrawer {hymnMap} />
  <ShortcutsModal />
</div>
