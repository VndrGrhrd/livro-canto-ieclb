import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';
import tailwindcss from '@tailwindcss/vite';
import { VitePWA } from 'vite-plugin-pwa';

const base = process.env.VITE_BASE_PATH ?? './';

export default defineConfig({
  base,
  plugins: [
    tailwindcss(),
    svelte(),
    VitePWA({
      registerType: 'autoUpdate',
      includeAssets: ['favicon.svg'],
      manifest: {
        name: 'Livro de Canto da IECLB',
        short_name: 'LCI',
        description: 'Partituras vetoriais, cifras e letras do Livro de Canto da IECLB',
        lang: 'pt-BR',
        theme_color: '#0a0e16',
        background_color: '#0a0e16',
        display: 'standalone',
        icons: [
          {
            src: 'favicon.svg',
            sizes: 'any',
            type: 'image/svg+xml',
            purpose: 'any maskable',
          },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,svg,ico,png,woff2}'],
        globIgnores: ['scores/**', 'downloads/**'],
        maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
        runtimeCaching: [
          {
            urlPattern: /\/scores\/.*\.(svg|png)$/i,
            handler: 'CacheFirst',
            options: {
              cacheName: 'lci-scores-assets',
              expiration: {
                maxEntries: 1500,
                maxAgeSeconds: 60 * 60 * 24 * 30,
              },
            },
          },
          {
            urlPattern: /\/(chords\/.*\.cho|data\/.*\.json)$/i,
            handler: 'StaleWhileRevalidate',
            options: {
              cacheName: 'lci-data-chords',
              expiration: {
                maxEntries: 700,
                maxAgeSeconds: 60 * 60 * 24 * 14,
              },
            },
          },
        ],
      },
    }),
  ],
});
