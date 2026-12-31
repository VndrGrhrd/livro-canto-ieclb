<script lang="ts">
  import type { Hymn } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import { buildSetlistShareUrl } from '../lib/setlist.js';
  import { navigateToHymn } from '../lib/router.svelte.js';

  interface Props {
    hymnMap: Map<string, Hymn>;
  }

  let { hymnMap }: Props = $props();
  let copiedLink = $state(false);

  const items = $derived(
    appState.setlist
      .map((id) => hymnMap.get(id))
      .filter((h): h is Hymn => Boolean(h)),
  );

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
  <div class="fixed inset-0 z-40 flex justify-end bg-black/40 backdrop-blur-xs">
    <button
      type="button"
      aria-label="Fechar painel"
      class="flex-1 cursor-default"
      onclick={() => (appState.setlistOpen = false)}
    ></button>

    <aside class="flex h-full w-full max-w-sm flex-col border-l border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
      <div class="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
        <h2 class="font-bold text-slate-900 dark:text-slate-100">
          Repertório do Culto ({items.length})
        </h2>
        <button
          type="button"
          onclick={() => (appState.setlistOpen = false)}
          class="rounded px-2 py-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          ✕
        </button>
      </div>

      <div class="flex-1 overflow-y-auto p-3">
        {#if items.length === 0}
          <p class="p-4 text-center text-sm text-slate-500 dark:text-slate-400">
            Nenhum hino adicionado ainda. Clique no botão <strong>+</strong> em qualquer hino para montar a lista do culto.
          </p>
        {:else}
          <ul class="space-y-2">
            {#each items as hymn, i (hymn.id)}
              <li class="flex items-center gap-1.5 rounded-lg border border-slate-200 p-2 dark:border-slate-800">
                <span class="w-5 text-center font-mono text-xs text-slate-400">{i + 1}.</span>
                <button
                  type="button"
                  onclick={() => openItem(hymn.id)}
                  class="min-w-0 flex-1 text-left"
                >
                  <div class="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                    LCI {hymn.lciNum} — {hymn.title}
                  </div>
                </button>
                <div class="flex shrink-0 items-center gap-0.5">
                  <button
                    type="button"
                    disabled={i === 0}
                    onclick={() => appState.moveSetlist(i, i - 1)}
                    class="rounded px-1.5 py-0.5 text-xs hover:bg-slate-100 disabled:opacity-30 dark:hover:bg-slate-800"
                    title="Subir"
                  >
                    ↑
                  </button>
                  <button
                    type="button"
                    disabled={i === items.length - 1}
                    onclick={() => appState.moveSetlist(i, i + 1)}
                    class="rounded px-1.5 py-0.5 text-xs hover:bg-slate-100 disabled:opacity-30 dark:hover:bg-slate-800"
                    title="Descer"
                  >
                    ↓
                  </button>
                  <button
                    type="button"
                    onclick={() => appState.toggleSetlist(hymn.id)}
                    class="rounded px-1.5 py-0.5 text-xs text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950"
                    title="Remover"
                  >
                    ✕
                  </button>
                </div>
              </li>
            {/each}
          </ul>
        {/if}
      </div>

      {#if items.length > 0}
        <div class="space-y-2 border-t border-slate-200 p-3 dark:border-slate-800">
          <button
            type="button"
            onclick={startSetlist}
            class="w-full rounded-lg bg-[#1e3a5f] px-3 py-2 text-sm font-semibold text-white hover:bg-[#162d4a]"
          >
            Iniciar culto (1º hino)
          </button>
          <div class="flex gap-2">
            <button
              type="button"
              onclick={copyShareLink}
              class="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              {copiedLink ? '✓ Link copiado!' : 'Copiar link compartilhável'}
            </button>
            <button
              type="button"
              onclick={() => appState.clearSetlist()}
              class="rounded-lg border border-rose-300 px-3 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-400 dark:hover:bg-rose-950"
            >
              Limpar
            </button>
          </div>
        </div>
      {/if}
    </aside>
  </div>
{/if}
