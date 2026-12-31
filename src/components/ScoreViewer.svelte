<script lang="ts">
  import type { Hymn } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import Icon from './Icon.svelte';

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
  <div class="toolbar">
    <div class="toolbar-group">
      <span class="toolbar-label">Zoom</span>
      <div class="stepper">
        <button
          type="button"
          onclick={() => appState.setScoreZoom(appState.scoreZoom - 15)}
          class="btn"
          title="Diminuir zoom"
          aria-label="Diminuir zoom"
        >
          <Icon name="minus" size={14} stroke={2} />
        </button>
        <button
          type="button"
          onclick={() => appState.setScoreZoom(100)}
          class="btn stepper-value w-auto! min-w-14! px-1.5! text-[12px]!"
          title="Resetar zoom"
        >
          {appState.scoreZoom}%
        </button>
        <button
          type="button"
          onclick={() => appState.setScoreZoom(appState.scoreZoom + 15)}
          class="btn"
          title="Aumentar zoom"
          aria-label="Aumentar zoom"
        >
          <Icon name="plus" size={14} stroke={2} />
        </button>
      </div>
    </div>

    {#if hymn.pageCount > 1}
      <div class="ml-auto hidden items-center lg:flex">
        <div class="seg" role="group" aria-label="Layout das páginas">
          <button
            type="button"
            onclick={() => appState.setScoreLayout('single')}
            aria-pressed={appState.scoreLayout === 'single'}
            class="seg-item"
          >
            1 página
          </button>
          <button
            type="button"
            onclick={() => appState.setScoreLayout('double')}
            aria-pressed={appState.scoreLayout === 'double'}
            class="seg-item"
          >
            2 páginas
          </button>
        </div>
      </div>
    {/if}
  </div>

  <div
    class="grid gap-4 {hymn.pageCount > 1 && appState.scoreLayout === 'double'
      ? 'lg:grid-cols-2'
      : 'grid-cols-1'}"
  >
    {#each hymn.scores as src, idx (src)}
      <div class="scroll-thin overflow-x-auto rounded-[14px] bg-paper p-3 shadow-[var(--shadow-raised)] sm:p-5">
        {#if failedPages[src]}
          <div class="p-8 text-center text-[13px] text-slate-500">
            <p class="font-medium text-slate-700">Partitura SVG ainda não gerada para este hino.</p>
            <p class="mt-1.5 text-[12px]">
              Execute <code class="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11.5px]">python3 scripts/build_dataset.py</code> para gerar todos os 795 SVGs.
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
