<script lang="ts">
  import type { Hymn } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';

  interface Props {
    hymn: Hymn;
  }

  let { hymn }: Props = $props();
  let failedPages = $state<Record<string, boolean>>({});

  $effect(() => {
    // Reset error state whenever hymn changes
    void hymn.id;
    failedPages = {};
  });

  function markFailed(src: string) {
    failedPages = { ...failedPages, [src]: true };
  }
</script>

<div class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-900">
    <div class="flex items-center gap-1.5">
      <span class="font-medium text-slate-500 dark:text-slate-400">Zoom:</span>
      <button
        type="button"
        onclick={() => appState.setScoreZoom(appState.scoreZoom - 15)}
        class="rounded border border-slate-300 px-2 py-1 font-bold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      >
        −
      </button>
      <button
        type="button"
        onclick={() => appState.setScoreZoom(100)}
        class="min-w-12 rounded border border-slate-200 px-2 py-1 font-mono dark:border-slate-700"
        title="Resetar zoom"
      >
        {appState.scoreZoom}%
      </button>
      <button
        type="button"
        onclick={() => appState.setScoreZoom(appState.scoreZoom + 15)}
        class="rounded border border-slate-300 px-2 py-1 font-bold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      >
        +
      </button>
    </div>

    {#if hymn.pageCount > 1}
      <div class="hidden items-center gap-1 lg:flex">
        <button
          type="button"
          onclick={() => appState.setScoreLayout('single')}
          class="rounded px-2.5 py-1 font-medium {appState.scoreLayout === 'single'
            ? 'bg-[#1e3a5f] text-white'
            : 'border border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300'}"
        >
          1 página
        </button>
        <button
          type="button"
          onclick={() => appState.setScoreLayout('double')}
          class="rounded px-2.5 py-1 font-medium {appState.scoreLayout === 'double'
            ? 'bg-[#1e3a5f] text-white'
            : 'border border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300'}"
        >
          2 páginas
        </button>
      </div>
    {/if}
  </div>

  <div
    class="grid gap-4 {hymn.pageCount > 1 && appState.scoreLayout === 'double'
      ? 'lg:grid-cols-2'
      : 'grid-cols-1'}"
  >
    {#each hymn.scores as src, idx (src)}
      <div class="overflow-x-auto rounded-xl border border-slate-200 bg-white p-2 shadow-sm dark:border-slate-700">
        {#if failedPages[src]}
          <div class="p-8 text-center text-sm text-slate-500 dark:text-slate-400">
            <p class="font-medium">Partitura SVG ainda não gerada para este hino.</p>
            <p class="mt-1 text-xs">
              Execute <code class="rounded bg-slate-100 px-1.5 py-0.5 dark:bg-slate-800">python3 scripts/build_dataset.py</code> para gerar todos os 795 SVGs.
            </p>
          </div>
        {:else}
          <img
            src={src}
            alt="Partitura de LCI {hymn.lciNum} — {hymn.title} (página {idx + 1})"
            loading={idx === 0 ? 'eager' : 'lazy'}
            onerror={() => markFailed(src)}
            style="width: {appState.scoreZoom}%; max-width: none;"
            class="score-svg-img mx-auto block h-auto select-none"
          />
        {/if}
      </div>
    {/each}
  </div>
</div>
