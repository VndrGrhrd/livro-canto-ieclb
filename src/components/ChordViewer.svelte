<script lang="ts">
  import type { ChordStatus, Hymn } from '../lib/types.js';
  import { formatOverlineLine, renderChordSheet, type ParsedChordSheet } from '../lib/chords.js';
  import { appState } from '../lib/stores/app.svelte.js';
  import Icon from './Icon.svelte';

  interface Props {
    hymn: Hymn;
    chordFile?: string;
    chordKey?: string | null;
    versionStatus?: ChordStatus;
    transposeKey?: string;
  }

  let { hymn, chordFile, chordKey, versionStatus, transposeKey }: Props = $props();

  let rawCho = $state<string | null>(null);
  let loading = $state(false);
  let errorMsg = $state<string | null>(null);
  let copied = $state(false);

  // Auto-scroll state
  let autoScrolling = $state(false);
  let scrollSpeed = $state(1);

  const activeChordFile = $derived(chordFile ?? hymn.chordFile);
  const activeKey = $derived(chordKey !== undefined ? chordKey : hymn.key);
  const activeTransposeKey = $derived(transposeKey ?? hymn.id);
  const semitones = $derived(appState.getTranspose(activeTransposeKey));

  const parsed = $derived.by<ParsedChordSheet | null>(() => {
    if (!rawCho) return null;
    try {
      return renderChordSheet(rawCho, semitones);
    } catch {
      return null;
    }
  });

  const isDraft = $derived(
    versionStatus ? versionStatus === 'draft' : Boolean(parsed?.isDraft),
  );

  $effect(() => {
    const file = activeChordFile;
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
    `https://github.com/VndrGrhrd/livro-canto-ieclb/edit/main/public/${activeChordFile}`,
  );
</script>

<div class="space-y-3">
  <div class="toolbar">
    <!-- Transposição -->
    <div class="toolbar-group">
      <span class="toolbar-label">Tom</span>
      <div class="stepper">
        <button
          type="button"
          onclick={() => appState.setTranspose(activeTransposeKey, semitones - 1)}
          class="btn font-mono text-[12px]"
          title="Baixar meio tom"
          aria-label="Baixar meio tom"
        >
          −½
        </button>
        <span class="stepper-value text-gold!" aria-live="polite">
          {parsed?.displayKey ?? activeKey ?? '—'}
        </span>
        <button
          type="button"
          onclick={() => appState.setTranspose(activeTransposeKey, semitones + 1)}
          class="btn font-mono text-[12px]"
          title="Subir meio tom"
          aria-label="Subir meio tom"
        >
          +½
        </button>
      </div>
      {#if semitones !== 0}
        <button
          type="button"
          onclick={() => appState.setTranspose(activeTransposeKey, 0)}
          class="btn btn-sm"
          title="Voltar ao tom original"
        >
          Original
          <span class="font-mono text-[11px] text-subtle">{semitones > 0 ? '+' : ''}{semitones}</span>
        </button>
      {/if}
    </div>

    <!-- Fonte -->
    <div class="toolbar-group">
      <span class="toolbar-label hidden sm:inline">Fonte</span>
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

    <!-- Auto-scroll -->
    <div class="toolbar-group gap-1.5">
      <button
        type="button"
        onclick={() => (autoScrolling = !autoScrolling)}
        aria-pressed={autoScrolling}
        class="btn btn-soft"
      >
        <Icon name={autoScrolling ? 'pause' : 'play'} size={13} />
        {autoScrolling ? 'Pausar' : 'Rolar'}
      </button>
      {#if autoScrolling}
        <select
          bind:value={scrollSpeed}
          aria-label="Velocidade de rolagem"
          class="h-8 appearance-none rounded-lg bg-surface-2 px-2.5 py-0 leading-8 font-mono text-[12px] font-semibold text-fg-soft transition-colors hover:bg-surface-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
        >
          <option value={1}>1x</option>
          <option value={2}>2x</option>
          <option value={3}>3x</option>
          <option value={4}>4x</option>
        </select>
      {/if}
    </div>

    <div class="toolbar-group ml-auto gap-0.5">
      <button type="button" onclick={() => appState.toggleShowChords()} class="btn">
        <Icon name={appState.showChords ? 'eye-off' : 'eye'} size={15} />
        {appState.showChords ? 'Ocultar cifras' : 'Mostrar cifras'}
      </button>
      <button type="button" onclick={copyChords} class="btn {copied ? 'text-success!' : ''}">
        <Icon name={copied ? 'check' : 'copy'} size={15} />
        {copied ? 'Copiado' : 'Copiar'}
      </button>
    </div>
  </div>

  {#if loading}
    <div class="surface p-10 text-center text-[13px] text-subtle">Carregando cifra…</div>
  {:else if errorMsg}
    <div class="surface p-10 text-center text-[13px] text-muted">
      <p class="font-medium text-fg-soft">{errorMsg}</p>
      <p class="mt-1.5 text-[12px] text-subtle">
        Execute <code class="rounded-md bg-surface-2 px-1.5 py-0.5 font-mono text-[11.5px]">python3 scripts/build_dataset.py</code> para extrair todas as cifras.
      </p>
    </div>
  {:else if parsed}
    {#if isDraft}
      <div class="notice py-2 text-[12.5px]">
        <span class="notice-dot bg-gold"></span>
        <span class="text-muted">
          <strong class="font-semibold text-fg">Rascunho — em revisão</strong>
          <span class="mx-1.5 text-subtle">·</span>
          gerado automaticamente e pode conter pequenas imprecisões.
        </span>
        <a
          href={githubEditUrl}
          target="_blank"
          rel="noopener noreferrer"
          class="text-link ml-auto inline-flex items-center gap-1 text-[12.5px]"
        >
          Revisar .cho no GitHub
          <Icon name="arrow-up-right" size={13} />
        </a>
      </div>
    {/if}

    <article
      class="surface px-4 py-6 sm:px-10 sm:py-9 lg:px-12 lg:py-10"
      style="font-size: {appState.chordFontSize}px;"
    >
      <div class="chord-sheet">
        {#each parsed.paragraphs as para}
          <div class="chord-stanza {para.type === 'chorus' ? 'is-chorus' : ''}">
            {#each para.lines as line}
              {#if line.type === 'comment'}
                <p class="chord-comment">
                  {line.comment}
                </p>
              {:else if line.type === 'chord-lyrics'}
                {@const overline = line.lyricLine !== undefined ? { chordLine: line.chordLine ?? '', lyricLine: line.lyricLine } : formatOverlineLine(line.pairs)}
                <div class="chord-line-block">
                  {#if appState.showChords && overline.chordLine}
                    <div class="chord-symbol">{overline.chordLine}</div>
                  {/if}
                  {#if overline.lyricLine}
                    <div class="chord-lyric">{overline.lyricLine}</div>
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
