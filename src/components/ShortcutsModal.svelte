<script lang="ts">
  import { appState } from '../lib/stores/app.svelte.js';

  const SHORTCUTS = [
    { key: 'Home', desc: 'Voltar para o Índice' },
    { key: '/', desc: 'Focar na caixa de busca' },
    { key: '← / →', desc: 'Hino anterior / próximo' },
    { key: 'C', desc: 'Alternar Partitura → Cifra → Letra' },
    { key: '1 / 2 / 3', desc: 'Ir direto para Partitura / Cifra / Letra' },
    { key: 'D', desc: 'Alternar Modo Escuro' },
    { key: 'F', desc: 'Alternar Tela Cheia' },
    { key: '+ / −', desc: 'Aumentar / diminuir zoom ou fonte' },
    { key: 'Esc', desc: 'Fechar painéis ou limpar busca' },
    { key: '?', desc: 'Mostrar / ocultar esta ajuda' },
  ];
</script>

{#if appState.shortcutsOpen}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
    <div class="w-full max-w-md rounded-xl border border-slate-200 bg-white p-5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
      <div class="mb-3 flex items-center justify-between">
        <h2 class="text-base font-bold text-slate-900 dark:text-slate-100">Atalhos de Teclado</h2>
        <button
          type="button"
          onclick={() => (appState.shortcutsOpen = false)}
          class="rounded px-2 py-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          ✕
        </button>
      </div>

      <dl class="divide-y divide-slate-100 text-sm dark:divide-slate-800">
        {#each SHORTCUTS as s}
          <div class="flex items-center justify-between py-2">
            <dt class="text-slate-600 dark:text-slate-300">{s.desc}</dt>
            <dd class="rounded border border-slate-300 bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200">
              {s.key}
            </dd>
          </div>
        {/each}
      </dl>
    </div>
  </div>
{/if}
