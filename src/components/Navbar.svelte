<script lang="ts">
  import { appState } from '../lib/stores/app.svelte.js';
  import { navigateToIndex } from '../lib/router.svelte.js';
  import Icon from './Icon.svelte';
  import BrandMark from './BrandMark.svelte';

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

<header
  class="sticky top-0 z-30 border-b border-line bg-bg/85 backdrop-blur-md supports-[backdrop-filter]:bg-bg/75"
>
  <div class="mx-auto flex h-14 max-w-6xl items-center gap-2 px-3 sm:gap-4 sm:px-5">
    <button
      type="button"
      onclick={navigateToIndex}
      class="group -ml-1 flex shrink-0 items-center gap-2.5 rounded-lg py-1 pr-2 pl-1 text-left transition-colors hover:bg-surface-2"
      title="Voltar ao índice (Tecla Home)"
      aria-label="Livro de Canto da IECLB — voltar ao índice"
    >
      <BrandMark size={28} />
      <span class="hidden flex-col leading-none sm:flex">
        <span class="text-[14px] font-semibold tracking-[-0.01em] text-fg">Livro de Canto</span>
        <span class="mt-[3px] text-[10px] font-semibold tracking-[0.14em] text-subtle">IECLB</span>
      </span>
    </button>

    <div class="group relative min-w-0 flex-1 sm:max-w-xl">
      <Icon
        name="search"
        size={15}
        class="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-subtle transition-colors group-focus-within:text-accent-text"
      />
      <input
        bind:this={searchInput}
        type="search"
        value={appState.searchQuery}
        oninput={handleSearchInput}
        placeholder="Buscar LCI, HPD, CEG, título, autor ou letra…"
        aria-label="Buscar hinos"
        class="h-9 w-full text-ellipsis rounded-[10px] bg-surface-2 pr-10 pl-9 text-[14px] text-fg shadow-[inset_0_0_0_1px_var(--c-line)] transition-[background-color,box-shadow] placeholder:text-subtle hover:bg-surface-3/70 focus:bg-surface focus:shadow-[inset_0_0_0_1px_color-mix(in_srgb,var(--c-accent)_55%,transparent),0_0_0_3px_color-mix(in_srgb,var(--c-accent)_16%,transparent)] focus:outline-none"
      />
      {#if appState.searchQuery}
        <button
          type="button"
          onclick={clearSearch}
          aria-label="Limpar busca"
          class="btn btn-sm btn-icon absolute top-1/2 right-1 h-7 w-7 -translate-y-1/2"
        >
          <Icon name="x" size={14} />
        </button>
      {:else}
        <span class="kbd pointer-events-none absolute top-1/2 right-2 hidden -translate-y-1/2 sm:inline-flex">/</span>
      {/if}
    </div>

    <nav class="ml-auto flex shrink-0 items-center gap-0.5 sm:gap-1" aria-label="Ações">
      <a
        href="downloads/Livro-de-Canto-da-IECLB-com-indice.pdf"
        download="Livro de Canto da IECLB - Harmonização a três vozes (com índice).pdf"
        class="btn"
        title="Baixar PDF completo com índice (13,2 MB)"
        aria-label="Baixar PDF completo com índice"
      >
        <Icon name="download" size={16} />
        <span class="hidden lg:inline">Baixar PDF</span>
        <span class="hidden sm:inline lg:hidden">PDF</span>
      </a>

      <button
        type="button"
        onclick={() => (appState.setlistOpen = !appState.setlistOpen)}
        class="btn"
        aria-pressed={appState.setlistOpen}
        title="Abrir Lista de Culto (Repertório)"
      >
        <Icon name="list" size={16} />
        <span class="hidden md:inline">Repertório</span>
        <span class="sr-only md:hidden">Lista</span>
        {#if appState.setlist.length > 0}
          <span class="count-pill">{appState.setlist.length}</span>
        {/if}
      </button>

      <span class="mx-1 hidden h-5 w-px bg-line-strong sm:block" aria-hidden="true"></span>

      <button
        type="button"
        onclick={() => appState.toggleDark()}
        class="btn btn-icon"
        title="Alternar modo escuro (Tecla D)"
        aria-label="Alternar modo escuro"
      >
        <Icon name={appState.dark ? 'sun' : 'moon'} size={16} />
      </button>

      <button
        type="button"
        onclick={() => (appState.shortcutsOpen = !appState.shortcutsOpen)}
        class="btn btn-icon hidden sm:inline-flex"
        title="Atalhos de teclado (Tecla ?)"
        aria-label="Atalhos de teclado"
      >
        <Icon name="keyboard" size={17} />
      </button>
    </nav>
  </div>
</header>
