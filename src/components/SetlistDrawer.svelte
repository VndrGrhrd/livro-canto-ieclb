<script lang="ts">
  import type { Hymn } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import Icon from './Icon.svelte';
  import { buildSetlistShareUrl } from '../lib/setlist.js';
  import { cacheSetlistOffline, checkSetlistOffline, type OfflineCacheResult } from '../lib/offline.js';
  import { navigateToHymn } from '../lib/router.svelte.js';

  interface Props {
    hymnMap: Map<string, Hymn>;
  }

  let { hymnMap }: Props = $props();
  let copiedLink = $state(false);
  let offlineSaving = $state(false);
  let offlineProgress = $state<{ done: number; total: number } | null>(null);
  let offlineStatus = $state<OfflineCacheResult | null>(null);

  const items = $derived(
    appState.setlist
      .map((id) => hymnMap.get(id))
      .filter((h): h is Hymn => Boolean(h)),
  );

  const allOffline = $derived(
    offlineStatus !== null && offlineStatus.total > 0 && offlineStatus.cached >= offlineStatus.total,
  );

  $effect(() => {
    if (!appState.setlistOpen || items.length === 0) return;
    let cancelled = false;
    checkSetlistOffline(items)
      .then((res) => {
        if (!cancelled) offlineStatus = res;
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  });

  async function saveOffline() {
    if (items.length === 0 || offlineSaving) return;
    offlineSaving = true;
    offlineProgress = { done: 0, total: 0 };
    try {
      const res = await cacheSetlistOffline(items, (done, total) => {
        offlineProgress = { done, total };
      });
      offlineStatus = res;
    } finally {
      offlineSaving = false;
      offlineProgress = null;
    }
  }

  function startSetlist() {
    if (items.length === 0) return;
    appState.setlistNavActive = true;
    appState.setlistOpen = false;
    navigateToHymn(items[0].id);
  }

  function openItem(id: string) {
    appState.setlistNavActive = true;
    appState.setlistOpen = false;
    navigateToHymn(id);
  }

  async function copyShareLink() {
    if (items.length === 0) return;
    const url = buildSetlistShareUrl(window.location.href, appState.setlist);
    try {
      await navigator.clipboard.writeText(url);
      copiedLink = true;
      setTimeout(() => (copiedLink = false), 2000);
    } catch {}
  }
</script>

{#if appState.setlistOpen}
  <div class="fixed inset-0 z-40 flex justify-end bg-black/45 backdrop-blur-[2px]">
    <button
      type="button"
      aria-label="Fechar painel"
      class="flex-1 cursor-default"
      onclick={() => (appState.setlistOpen = false)}
    ></button>

    <aside
      class="flex h-full w-full max-w-sm flex-col bg-surface shadow-[var(--shadow-pop)]"
      aria-label="Repertório do culto"
    >
      <div class="flex items-center justify-between px-5 pt-5 pb-4">
        <div>
          <p class="eyebrow">Lista de culto</p>
          <h2 class="mt-1 flex items-center gap-2 text-[17px] font-semibold tracking-[-0.01em] text-fg">
            Repertório do Culto
            <span class="font-mono text-[13px] font-medium text-subtle tabular-nums">{items.length}</span>
          </h2>
        </div>
        <button
          type="button"
          onclick={() => (appState.setlistOpen = false)}
          class="btn btn-icon -mr-1.5"
          aria-label="Fechar"
        >
          <Icon name="x" size={16} />
        </button>
      </div>

      <div class="scroll-thin flex-1 overflow-y-auto border-t border-line px-3 py-3">
        {#if items.length === 0}
          <div class="flex flex-col items-center px-6 py-12 text-center">
            <span class="mb-3 inline-flex h-10 w-10 items-center justify-center rounded-full bg-surface-2 text-subtle">
              <Icon name="music" size={18} />
            </span>
            <p class="text-[13px] leading-relaxed text-muted">
              Nenhum hino adicionado ainda. Clique no botão <strong class="font-semibold text-fg">+</strong> em qualquer hino para montar a lista do culto.
            </p>
          </div>
        {:else}
          <ul class="space-y-0.5">
            {#each items as hymn, i (hymn.id)}
              <li class="group flex items-center gap-1 rounded-[10px] py-1 pr-1 pl-2 transition-colors hover:bg-surface-2">
                <span class="w-5 shrink-0 text-right font-mono text-[11.5px] text-subtle tabular-nums">{i + 1}</span>
                <button
                  type="button"
                  onclick={() => openItem(hymn.id)}
                  class="flex min-w-0 flex-1 items-baseline gap-2.5 rounded-md py-1.5 pl-2 text-left"
                >
                  <span class="shrink-0 font-mono text-[12px] font-semibold text-gold tabular-nums">
                    {hymn.lciNum !== null
                      ? hymn.lciNum
                      : hymn.hpdNums?.length
                        ? `HPD ${hymn.hpdNums[0]}`
                        : hymn.cegPages?.length
                          ? `CEG ${hymn.cegPages[0]}`
                          : hymn.congrenajePages?.length
                            ? `CNJE ${hymn.congrenajePages[0]}`
                            : '•'}
                  </span>
                  <span class="truncate text-[13.5px] font-medium text-fg-soft group-hover:text-fg">
                    {hymn.title}
                  </span>
                </button>
                <div class="flex shrink-0 items-center opacity-100 transition-opacity sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
                  <button
                    type="button"
                    disabled={i === 0}
                    onclick={() => appState.moveSetlist(i, i - 1)}
                    class="btn btn-sm btn-icon"
                    title="Subir"
                    aria-label="Subir"
                  >
                    <Icon name="chevron-up" size={14} />
                  </button>
                  <button
                    type="button"
                    disabled={i === items.length - 1}
                    onclick={() => appState.moveSetlist(i, i + 1)}
                    class="btn btn-sm btn-icon"
                    title="Descer"
                    aria-label="Descer"
                  >
                    <Icon name="chevron-down" size={14} />
                  </button>
                  <button
                    type="button"
                    onclick={() => appState.toggleSetlist(hymn.id)}
                    class="btn btn-sm btn-icon btn-danger"
                    title="Remover"
                    aria-label="Remover"
                  >
                    <Icon name="x" size={14} />
                  </button>
                </div>
              </li>
            {/each}
          </ul>
        {/if}
      </div>

      {#if items.length > 0}
        <div class="space-y-2 border-t border-line p-4">
          <button type="button" onclick={startSetlist} class="btn btn-primary h-10 w-full text-[13.5px]">
            <Icon name="play" size={13} />
            Iniciar culto (1º hino)
          </button>
          <button
            type="button"
            onclick={saveOffline}
            disabled={offlineSaving}
            class="btn btn-soft h-9 w-full {allOffline ? 'text-success!' : ''}"
            title="Baixar cifras e partituras de todos os hinos do repertório para uso sem internet"
          >
            <Icon name={allOffline ? 'check' : 'download'} size={14} />
            {#if offlineSaving && offlineProgress}
              Salvando offline… ({offlineProgress.done}/{offlineProgress.total || '…'})
            {:else if allOffline}
              Disponível offline ({offlineStatus?.total} arquivos)
            {:else if offlineStatus && offlineStatus.failed > 0}
              Tentar novamente ({offlineStatus.cached}/{offlineStatus.total} salvos)
            {:else}
              Salvar repertório offline
            {/if}
          </button>
          <div class="flex gap-1.5">
            <button
              type="button"
              onclick={copyShareLink}
              class="btn btn-soft flex-1 {copiedLink ? 'text-success!' : ''}"
            >
              <Icon name={copiedLink ? 'check' : 'link'} size={14} />
              {copiedLink ? 'Link copiado!' : 'Copiar link compartilhável'}
            </button>
            <button type="button" onclick={() => appState.clearSetlist()} class="btn btn-danger">
              <Icon name="trash" size={14} />
              Limpar
            </button>
          </div>
        </div>
      {/if}
    </aside>
  </div>
{/if}
