<script lang="ts">
  import { appState } from '../lib/stores/app.svelte.js';
  import { navigateToIndex } from '../lib/router.svelte.js';

  interface Props {
    searchInput?: HTMLInputElement | null;
    isHymnPage: boolean;
  }

  let { searchInput = $bindable(null), isHymnPage }: Props = $props();

  function handleSearchInput(e: Event) {
    const val = (e.currentTarget as HTMLInputElement).value;
    appState.searchQuery = val;
    if (isHymnPage && val.trim().length > 0) {
      navigateToIndex();
    }
  }

  function clearSearch() {
    appState.searchQuery = '';
    searchInput?.focus();
  }
</script>

<header class="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
  <div class="mx-auto flex max-w-6xl items-center gap-2 px-3 py-2 sm:gap-3 sm:px-4">
    <button
      type="button"
      onclick={navigateToIndex}
      class="flex shrink-0 items-center gap-2 rounded-lg px-2 py-1.5 text-left font-semibold text-slate-900 hover:bg-slate-100 dark:text-slate-100 dark:hover:bg-slate-800"
      title="Voltar ao índice (Tecla Home)"
    >
      <span class="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[#1e3a5f] text-xs font-bold text-white">
        LCI
      </span>
      <span class="hidden text-sm sm:inline">Livro de Canto</span>
    </button>

    <div class="relative flex-1">
      <input
        bind:this={searchInput}
        type="search"
        value={appState.searchQuery}
        oninput={handleSearchInput}
        placeholder="Buscar por número, título, tema, autor ou letra... (/)"
        aria-label="Buscar hinos"
        class="w-full rounded-lg border border-slate-300 bg-slate-50 py-1.5 pr-8 pl-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:bg-white focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:placeholder:text-slate-500 dark:focus:border-sky-400 dark:focus:bg-slate-900"
      />
      {#if appState.searchQuery}
        <button
          type="button"
          onclick={clearSearch}
          aria-label="Limpar busca"
          class="absolute top-1/2 right-2 -translate-y-1/2 rounded px-1 text-xs text-slate-500 hover:bg-slate-200 dark:text-slate-400 dark:hover:bg-slate-700"
        >
          ✕
        </button>
      {/if}
    </div>

    <a
      href="downloads/Livro-de-Canto-da-IECLB-com-indice.pdf"
      download="Livro de Canto da IECLB - Harmonização a três vozes (com índice).pdf"
      class="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
      title="Baixar PDF completo com índice (13,2 MB)"
      aria-label="Baixar PDF completo com índice"
    >
      <span>⬇</span>
      <span class="hidden lg:inline">Baixar PDF</span>
      <span class="lg:hidden">PDF</span>
    </a>

    <button
      type="button"
      onclick={() => (appState.setlistOpen = !appState.setlistOpen)}
      class="relative inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
      title="Abrir Lista de Culto (Repertório)"
    >
      <span class="hidden md:inline">Repertório</span>
      <span class="md:hidden">Lista</span>
      {#if appState.setlist.length > 0}
        <span class="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-sky-600 px-1.5 text-xs font-bold text-white">
          {appState.setlist.length}
        </span>
      {/if}
    </button>

    <button
      type="button"
      onclick={() => appState.toggleDark()}
      class="inline-flex shrink-0 items-center justify-center rounded-lg border border-slate-300 p-1.5 text-sm text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
      title="Alternar modo escuro (Tecla D)"
      aria-label="Alternar modo escuro"
    >
      {appState.dark ? '☀️' : '🌙'}
    </button>

    <button
      type="button"
      onclick={() => (appState.shortcutsOpen = !appState.shortcutsOpen)}
      class="hidden shrink-0 items-center justify-center rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-100 sm:inline-flex dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
      title="Atalhos de teclado (Tecla ?)"
      aria-label="Atalhos de teclado"
    >
      ?
    </button>
  </div>
</header>
