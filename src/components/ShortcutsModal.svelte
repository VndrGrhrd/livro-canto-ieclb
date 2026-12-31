<script lang="ts">
  import { appState } from '../lib/stores/app.svelte.js';
  import Icon from './Icon.svelte';

  const SHORTCUTS = [
    { key: 'Home', desc: 'Voltar para o Índice' },
    { key: '/', desc: 'Focar na caixa de busca' },
    { key: '← / →', desc: 'Hino anterior / próximo' },
    { key: 'C', desc: 'Alternar Partitura → Cifra → Letra' },
    { key: '1 / 2 / 3', desc: 'Ir direto para Partitura / Cifra / Letra' },
    { key: 'D', desc: 'Alternar Modo Escuro' },
    { key: 'F', desc: 'Alternar Tela Cheia' },
    { key: '+ / −', desc: 'Aumentar / diminuir zoom ou fonte' },
    { key: '0', desc: 'Restaurar zoom ou fonte padrão' },
    { key: 'Esc', desc: 'Fechar painéis ou limpar busca' },
    { key: '?', desc: 'Mostrar / ocultar esta ajuda' },
  ];
</script>

{#if appState.shortcutsOpen}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[2px]">
    <div
      class="w-full max-w-md rounded-2xl bg-surface p-2 shadow-[var(--shadow-pop)]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="shortcuts-title"
    >
      <div class="flex items-center justify-between px-3 pt-2 pb-3">
        <h2 id="shortcuts-title" class="text-[15px] font-semibold tracking-[-0.01em] text-fg">Atalhos de Teclado</h2>
        <button
          type="button"
          onclick={() => (appState.shortcutsOpen = false)}
          class="btn btn-icon -mr-1"
          aria-label="Fechar"
        >
          <Icon name="x" size={16} />
        </button>
      </div>

      <dl class="rounded-xl bg-surface-2/60 p-1 text-[13px]">
        {#each SHORTCUTS as s}
          <div class="flex items-center justify-between gap-4 rounded-lg px-3 py-2">
            <dt class="text-muted">{s.desc}</dt>
            <dd class="kbd shrink-0 text-fg-soft!">{s.key}</dd>
          </div>
        {/each}
      </dl>
    </div>
  </div>
{/if}
