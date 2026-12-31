<script lang="ts">
  import type { Hymn, LyricsEntry } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';

  interface Props {
    hymn: Hymn;
    lyricsEntry: LyricsEntry | undefined;
  }

  let { hymn, lyricsEntry }: Props = $props();
  let copied = $state(false);

  async function copyLyrics() {
    if (!lyricsEntry?.lyrics) return;
    try {
      await navigator.clipboard.writeText(`LCI ${hymn.lciNum} — ${hymn.title}\n\n${lyricsEntry.lyrics}`);
      copied = true;
      setTimeout(() => (copied = false), 1800);
    } catch {}
  }
</script>

<div class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-900">
    <div class="flex items-center gap-1">
      <span class="font-medium text-slate-500 dark:text-slate-400">Fonte:</span>
      <button
        type="button"
        onclick={() => appState.setChordFontSize(appState.chordFontSize - 1)}
        class="rounded border border-slate-300 px-2 py-1 font-semibold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      >
        A−
      </button>
      <button
        type="button"
        onclick={() => appState.setChordFontSize(appState.chordFontSize + 1)}
        class="rounded border border-slate-300 px-2 py-1 font-semibold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      >
        A+
      </button>
    </div>

    <div class="flex items-center gap-2">
      {#if lyricsEntry?.sourceUrl ?? hymn.sourceUrl}
        <a
          href={lyricsEntry?.sourceUrl ?? hymn.sourceUrl ?? '#'}
          target="_blank"
          rel="noopener noreferrer"
          class="rounded border border-slate-300 px-2.5 py-1 font-medium text-sky-700 hover:bg-slate-100 dark:border-slate-700 dark:text-sky-400 dark:hover:bg-slate-800"
        >
          Portal Luterano ↗
        </a>
      {/if}
      <button
        type="button"
        onclick={copyLyrics}
        class="rounded border border-slate-300 px-2.5 py-1 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      >
        {copied ? '✓ Copiada' : 'Copiar letra'}
      </button>
    </div>
  </div>

  {#if lyricsEntry?.lyrics}
    <article
      class="rounded-xl border border-slate-200 bg-white p-5 leading-relaxed shadow-sm sm:p-7 dark:border-slate-800 dark:bg-slate-900"
      style="font-size: {appState.chordFontSize}px;"
    >
      <div class="whitespace-pre-line text-slate-800 dark:text-slate-100">
        {lyricsEntry.lyrics}
      </div>
    </article>
  {:else}
    <div class="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
      Letra não disponível para este hino.
    </div>
  {/if}
</div>
