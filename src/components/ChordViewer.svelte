<script lang="ts">
  import type { Hymn } from '../lib/types.js';
  import { formatOverlineLine, renderChordSheet, type ParsedChordSheet } from '../lib/chords.js';
  import { appState } from '../lib/stores/app.svelte.js';

  interface Props {
    hymn: Hymn;
  }

  let { hymn }: Props = $props();

  let rawCho = $state<string | null>(null);
  let loading = $state(false);
  let errorMsg = $state<string | null>(null);
  let copied = $state(false);

  // Auto-scroll state
  let autoScrolling = $state(false);
  let scrollSpeed = $state(1);

  const semitones = $derived(appState.getTranspose(hymn.id));

  const parsed = $derived.by<ParsedChordSheet | null>(() => {
    if (!rawCho) return null;
    try {
      return renderChordSheet(rawCho, semitones);
    } catch {
      return null;
    }
  });

  $effect(() => {
    const file = hymn.chordFile;
    let cancelled = false;
    loading = true;
    errorMsg = null;
    rawCho = null;
    autoScrolling = false;

    fetch(file)
      .then((res) => {
        if (!res.ok) throw new Error('not-found');
        return res.text();
      })
      .then((text) => {
        if (!cancelled) {
          rawCho = text;
          loading = false;
        }
      })
      .catch(() => {
        if (!cancelled) {
          errorMsg = 'Arquivo de cifra (.cho) ainda não gerado para este hino.';
          loading = false;
        }
      });

    return () => {
      cancelled = true;
    };
  });

  $effect(() => {
    if (!autoScrolling) return;
    let rafId = 0;
    let lastTime = performance.now();

    const step = (now: number) => {
      const dt = (now - lastTime) / 1000;
      lastTime = now;
      window.scrollBy(0, dt * (18 + scrollSpeed * 14));
      if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 2) {
        autoScrolling = false;
        return;
      }
      rafId = requestAnimationFrame(step);
    };
    rafId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(rafId);
  });

  async function copyChords() {
    if (!rawCho) return;
    try {
      await navigator.clipboard.writeText(appState.showChords ? rawCho : (parsed?.plainLyrics ?? rawCho));
      copied = true;
      setTimeout(() => (copied = false), 1800);
    } catch {}
  }

  const githubEditUrl = $derived(
    `https://github.com/VndrGrhrd/livro-canto-ieclb/edit/main/public/${hymn.chordFile}`,
  );
</script>

<div class="space-y-3">
  <div class="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-900">
    <!-- Transposição -->
    <div class="flex items-center gap-1">
      <span class="font-medium text-slate-500 dark:text-slate-400">Tom:</span>
      <button
        type="button"
        onclick={() => appState.setTranspose(hymn.id, semitones - 1)}
        class="rounded border border-slate-300 px-2 py-1 font-bold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
        title="Baixar meio tom"
      >
        −½
      </button>
      <span class="min-w-10 text-center font-mono text-sm font-bold text-amber-700 dark:text-amber-400">
        {parsed?.displayKey ?? hymn.key ?? '—'}
      </span>
      <button
        type="button"
        onclick={() => appState.setTranspose(hymn.id, semitones + 1)}
        class="rounded border border-slate-300 px-2 py-1 font-bold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
        title="Subir meio tom"
      >
        +½
      </button>
      {#if semitones !== 0}
        <button
          type="button"
          onclick={() => appState.setTranspose(hymn.id, 0)}
          class="rounded bg-slate-100 px-2 py-1 text-[11px] hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700"
        >
          Original
        </button>
      {/if}
    </div>

    <span class="hidden h-4 w-px bg-slate-200 sm:inline dark:bg-slate-700"></span>

    <!-- Fonte -->
    <div class="flex items-center gap-1">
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

    <span class="hidden h-4 w-px bg-slate-200 sm:inline dark:bg-slate-700"></span>

    <!-- Auto-scroll -->
    <div class="flex items-center gap-1">
      <button
        type="button"
        onclick={() => (autoScrolling = !autoScrolling)}
        class="rounded px-2.5 py-1 font-medium {autoScrolling
          ? 'bg-emerald-600 text-white'
          : 'border border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800'}"
      >
        {autoScrolling ? '⏸ Pausar' : '▶ Rolar'}
      </button>
      {#if autoScrolling}
        <select
          bind:value={scrollSpeed}
          aria-label="Velocidade de rolagem"
          class="rounded border border-slate-300 bg-white px-1.5 py-1 dark:border-slate-700 dark:bg-slate-800"
        >
          <option value={1}>1x</option>
          <option value={2}>2x</option>
          <option value={3}>3x</option>
          <option value={4}>4x</option>
        </select>
      {/if}
    </div>

    <div class="ml-auto flex items-center gap-1.5">
      <button
        type="button"
        onclick={() => appState.toggleShowChords()}
        class="rounded border border-slate-300 px-2.5 py-1 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      >
        {appState.showChords ? 'Ocultar cifras' : 'Mostrar cifras'}
      </button>
      <button
        type="button"
        onclick={copyChords}
        class="rounded border border-slate-300 px-2.5 py-1 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      >
        {copied ? '✓ Copiado' : 'Copiar'}
      </button>
    </div>
  </div>

  {#if loading}
    <div class="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900">
      Carregando cifra…
    </div>
  {:else if errorMsg}
    <div class="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
      <p class="font-medium">{errorMsg}</p>
      <p class="mt-1 text-xs">
        Execute <code class="rounded bg-slate-100 px-1.5 py-0.5 dark:bg-slate-800">python3 scripts/build_dataset.py</code> para extrair todas as cifras.
      </p>
    </div>
  {:else if parsed}
    {#if parsed.isDraft}
      <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
        <span>Rascunho gerado automaticamente do PDF — pode conter pequenas imprecisões de acidentes ou repetições.</span>
        <a
          href={githubEditUrl}
          target="_blank"
          rel="noopener noreferrer"
          class="font-semibold underline hover:text-amber-700 dark:hover:text-amber-100"
        >
          Revisar .cho no GitHub ↗
        </a>
      </div>
    {/if}

    <article
      class="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6 dark:border-slate-800 dark:bg-slate-900"
      style="font-size: {appState.chordFontSize}px;"
    >
      <div class="space-y-8 font-mono">
        {#each parsed.paragraphs as para}
          <div
            class="space-y-2 {para.type === 'chorus'
              ? 'border-l-4 border-sky-500 pl-3 dark:border-sky-400'
              : ''}"
          >
            {#each para.lines as line}
              {#if line.type === 'comment'}
                <p class="font-sans text-sm font-semibold italic text-slate-500 dark:text-slate-400">
                  {line.comment}
                </p>
              {:else if line.type === 'chord-lyrics'}
                {@const overline = line.lyricLine !== undefined ? { chordLine: line.chordLine ?? '', lyricLine: line.lyricLine } : formatOverlineLine(line.pairs)}
                <div class="chord-line-block">
                  {#if appState.showChords && overline.chordLine}
                    <div class="chord-symbol text-amber-700 dark:text-amber-400">
                      {overline.chordLine}
                    </div>
                  {/if}
                  {#if overline.lyricLine}
                    <div class="chord-lyric text-slate-900 dark:text-slate-100">
                      {overline.lyricLine}
                    </div>
                  {/if}
                </div>
              {/if}
            {/each}
          </div>
        {/each}
      </div>
    </article>
  {/if}
</div>
