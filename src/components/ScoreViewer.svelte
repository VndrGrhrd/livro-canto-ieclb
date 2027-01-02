<script lang="ts">
  import type { Hymn } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import Icon from './Icon.svelte';

  interface Props {
    hymn: Hymn;
    scoreFiles?: string[];
  }

  let { hymn, scoreFiles }: Props = $props();
  let failedPages = $state<Record<string, boolean>>({});

  const activeScores = $derived(scoreFiles && scoreFiles.length > 0 ? scoreFiles : hymn.scores);

  $effect(() => {
    // Reset error state whenever hymn or score list changes
    void hymn.id;
    void activeScores.join('|');
    failedPages = {};
  });

  function markFailed(src: string) {
    failedPages = { ...failedPages, [src]: true };
  }

  const labelBadge = $derived(
    hymn.lciNum !== null
      ? `LCI ${hymn.lciNum}`
      : hymn.hpdNums?.length
        ? `HPD ${hymn.hpdNums[0]}`
        : hymn.cegPages?.length
          ? `CEG p.${hymn.cegPages[0]}`
          : hymn.congrenajePages?.length
            ? `CNJE ${hymn.congrenajePages[0]}`
            : hymn.title,
  );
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

    {#if activeScores.length > 1}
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

  {#if activeScores.length === 0}
    <div class="surface p-10 text-center text-[13px] text-subtle">
      Partitura não disponível para esta versão.
    </div>
  {:else}
    <div
      class="grid gap-4 {activeScores.length > 1 && appState.scoreLayout === 'double'
        ? 'lg:grid-cols-2'
        : 'grid-cols-1'}"
    >
      {#each activeScores as src, idx (src)}
        <div class="scroll-thin overflow-x-auto rounded-[14px] bg-paper p-3 shadow-[var(--shadow-raised)] sm:p-5">
          {#if failedPages[src]}
            <div class="p-8 text-center text-[13px] text-slate-500">
              <p class="font-medium text-slate-700">Partitura ainda não gerada para esta versão.</p>
              <p class="mt-1.5 text-[12px] text-slate-400">
                Arquivo esperado: <code class="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11.5px]">{src}</code>
              </p>
            </div>
          {:else}
            <img
              src={src}
              alt="Partitura de {labelBadge} — {hymn.title} (página {idx + 1})"
              loading={idx === 0 ? 'eager' : 'lazy'}
              onerror={() => markFailed(src)}
              style="width: {appState.scoreZoom}%; max-width: none;"
              class="score-svg-img mx-auto block h-auto select-none"
            />
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>
