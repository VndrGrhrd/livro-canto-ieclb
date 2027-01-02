<script lang="ts">
  import type { CatalogData } from '../lib/types.js';
  import Icon from './Icon.svelte';

  interface Props {
    catalog: CatalogData | null;
  }

  let { catalog }: Props = $props();

  const stats = $derived.by(() => {
    if (!catalog) return null;
    const hymns = catalog.hymns.length;
    let versions = 0;
    const scoreSet = new Set<string>();
    for (const h of catalog.hymns) {
      if (h.chordVersions && h.chordVersions.length > 0) {
        versions += h.chordVersions.length;
        for (const v of h.chordVersions) {
          for (const s of v.scoreFiles) scoreSet.add(s);
        }
      } else {
        versions += 1;
        for (const s of h.scores) scoreSet.add(s);
      }
    }
    return { hymns, versions, scores: scoreSet.size };
  });

  const updatedLabel = $derived.by(() => {
    if (!catalog?.generatedAt) return null;
    const d = new Date(catalog.generatedAt);
    if (Number.isNaN(d.getTime())) return null;
    return d.toLocaleDateString('pt-BR', { day: '2-digit', month: 'short', year: 'numeric' });
  });
</script>

<footer class="mt-10 border-t border-line bg-surface/50">
  <div class="mx-auto max-w-6xl px-3 py-8 sm:px-5">
    <div class="grid gap-8 sm:grid-cols-2 lg:grid-cols-[1.1fr_1.2fr_1fr]">
      <!-- Acervo -->
      <div>
        <p class="eyebrow">Acervo disponível</p>
        {#if stats}
          <dl class="mt-3 flex flex-wrap gap-x-6 gap-y-2">
            <div>
              <dd class="font-mono text-[20px] font-semibold tracking-[-0.02em] text-gold tabular-nums">
                {stats.hymns.toLocaleString('pt-BR')}
              </dd>
              <dt class="text-[12px] text-subtle">hinos únicos</dt>
            </div>
            <div>
              <dd class="font-mono text-[20px] font-semibold tracking-[-0.02em] text-fg tabular-nums">
                {stats.versions.toLocaleString('pt-BR')}
              </dd>
              <dt class="text-[12px] text-subtle">versões de cifras</dt>
            </div>
            <div>
              <dd class="font-mono text-[20px] font-semibold tracking-[-0.02em] text-fg tabular-nums">
                {stats.scores.toLocaleString('pt-BR')}
              </dd>
              <dt class="text-[12px] text-subtle">partituras</dt>
            </div>
          </dl>
        {:else}
          <p class="mt-2 text-[13px] text-subtle">Carregando estatísticas…</p>
        {/if}
        {#if updatedLabel}
          <p class="mt-3 text-[11.5px] text-subtle">
            Catálogo atualizado em {updatedLabel}.
          </p>
        {/if}
      </div>

      <!-- Fontes e créditos -->
      <div>
        <p class="eyebrow">Fontes e créditos</p>
        <ul class="mt-3 space-y-1.5 text-[12.5px] leading-snug text-muted">
          <li>
            <strong class="font-semibold text-fg-soft">LCI</strong> — Livro de Canto da IECLB
            (<a
              href="https://www.luterano.org.br/"
              target="_blank"
              rel="noopener noreferrer"
              class="text-link">Portal Luterano</a>)
          </li>
          <li>
            <strong class="font-semibold text-fg-soft">HPD</strong> — Hinário para o Povo de Deus (Acervo legado IECLB)
          </li>
          <li>
            <strong class="font-semibold text-fg-soft">CEG</strong> — Cantando em Grupos &amp; acervo
            <a
              href="https://kilchb.de/musica/"
              target="_blank"
              rel="noopener noreferrer"
              class="text-link">kilchb.de/musica</a>
          </li>
          <li>
            <strong class="font-semibold text-fg-soft">CNJE</strong> — Cancioneiro CONGRENAJE 2025
          </li>
        </ul>
      </div>

      <!-- Desenvolvedor e contato -->
      <div>
        <p class="eyebrow">Projeto e contato</p>
        <p class="mt-3 text-[12.5px] leading-relaxed text-muted">
          Projeto comunitário e não oficial desenvolvido por
          <a
            href="https://github.com/VndrGrhrd"
            target="_blank"
            rel="noopener noreferrer"
            class="text-link font-semibold">VndrGrhrd</a>.
          Sugestões, correções de cifras ou contato podem ser feitos pelo GitHub.
        </p>
        <div class="mt-3 flex flex-wrap gap-1.5">
          <a
            href="https://github.com/VndrGrhrd/livro-canto-ieclb"
            target="_blank"
            rel="noopener noreferrer"
            class="btn btn-sm btn-soft"
          >
            Repositório GitHub
            <Icon name="arrow-up-right" size={13} />
          </a>
          <a
            href="https://github.com/VndrGrhrd/livro-canto-ieclb/issues"
            target="_blank"
            rel="noopener noreferrer"
            class="btn btn-sm btn-soft"
          >
            Reportar erro / Contato
            <Icon name="arrow-up-right" size={13} />
          </a>
        </div>
      </div>
    </div>

    <div class="mt-7 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4 text-[11.5px] text-subtle">
      <p>
        As letras, melodias e harmonizações pertencem aos seus respectivos autores, tradutores e editoras.
        Uso voltado ao apoio litúrgico e comunitário.
      </p>
      <p class="shrink-0">Instalável como PWA — hinos abertos e salvos no repertório ficam disponíveis offline.</p>
    </div>
  </div>
</footer>
