<script lang="ts">
  import type { Hymn, LyricsEntry } from '../lib/types.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import Icon from './Icon.svelte';

  interface Props {
    hymn: Hymn;
    lyricsEntry: LyricsEntry | undefined;
  }

  let { hymn, lyricsEntry }: Props = $props();
  let copied = $state(false);

  async function copyLyrics() {
    if (!lyricsEntry?.lyrics) return;
    try {
      const prefix =
        hymn.lciNum !== null
          ? `LCI ${hymn.lciNum} — `
          : hymn.hpdNums?.length
            ? `HPD ${hymn.hpdNums[0]} — `
            : '';
      await navigator.clipboard.writeText(`${prefix}${hymn.title}\n\n${lyricsEntry.lyrics}`);
      copied = true;
      setTimeout(() => (copied = false), 1800);
    } catch {}
  }
</script>

<div class="space-y-3">
  <div class="toolbar">
    <div class="toolbar-group">
      <span class="toolbar-label">Fonte</span>
      <div class="stepper">
        <button
          type="button"
          onclick={() => appState.setChordFontSize(appState.chordFontSize - 1)}
          class="btn text-[12px]"
          title="Diminuir fonte"
          aria-label="Diminuir fonte"
        >
          A−
        </button>
        <span class="stepper-value min-w-8! text-[12px]! text-muted!">{appState.chordFontSize}</span>
        <button
          type="button"
          onclick={() => appState.setChordFontSize(appState.chordFontSize + 1)}
          class="btn text-[14px]"
          title="Aumentar fonte"
          aria-label="Aumentar fonte"
        >
          A+
        </button>
      </div>
    </div>

    <div class="toolbar-group ml-auto gap-0.5">
      {#if lyricsEntry?.sourceUrl ?? hymn.sourceUrl}
        <a
          href={lyricsEntry?.sourceUrl ?? hymn.sourceUrl ?? '#'}
          target="_blank"
          rel="noopener noreferrer"
          class="btn"
        >
          Portal Luterano
          <Icon name="arrow-up-right" size={14} />
        </a>
      {/if}
      <button type="button" onclick={copyLyrics} class="btn {copied ? 'text-success!' : ''}">
        <Icon name={copied ? 'check' : 'copy'} size={15} />
        {copied ? 'Copiada' : 'Copiar letra'}
      </button>
    </div>
  </div>

  {#if lyricsEntry?.lyrics}
    <article
      class="surface px-5 py-7 sm:px-10 sm:py-10 lg:px-12"
      style="font-size: {appState.chordFontSize}px;"
    >
      <div class="lyrics-text">{lyricsEntry.lyrics}</div>
    </article>
  {:else}
    <div class="surface p-10 text-center text-[13px] text-subtle">
      Letra não disponível para este hino.
    </div>
  {/if}
</div>
