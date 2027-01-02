# Livro de Canto da IECLB

[![Deploy](https://github.com/VndrGrhrd/livro-canto-ieclb/actions/workflows/deploy.yml/badge.svg)](https://github.com/VndrGrhrd/livro-canto-ieclb/actions/workflows/deploy.yml)
![Svelte 5](https://img.shields.io/badge/Svelte-5-FF3E00?logo=svelte&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)
![PWA](https://img.shields.io/badge/PWA-Offline--first-5A0FC8)

Aplicação web **static-first e offline-first (PWA)** para consulta rápida de partituras vetoriais, cifras transponíveis e letras de **998 hinos** do ecossistema da IECLB — construída sem backend, com busca fonética em português e deploy automatizado no GitHub Pages.

> **Demo online:** https://vndrgrhrd.github.io/livro-canto-ieclb/  
> **Quer clonar, rodar ou gerar o dataset localmente?** Veja o guia em [`DEVELOPMENT.md`](./DEVELOPMENT.md).

---

## O que o projeto faz

Durante cultos e ensaios, músicos e lideranças precisam encontrar um hino em segundos — muitas vezes pelo número de **outro hinário**, por um trecho da letra ou por uma grafia aproximada — e alternar entre **partitura**, **cifra** e **letra**, mesmo em igrejas com sinal de internet instável ou inexistente.

O **Livro de Canto da IECLB** reúne todo esse acervo em um único aplicativo web rápido, instalável e gratuito:

- **Partituras em SVG vetorial** — visualização nítida em qualquer tela ou zoom, com fallback em PNG, modo de 1 ou 2 páginas e inversão para modo escuro.
- **Cifras interativas (ChordPro)** — transposição instantânea de tom (`-½` / `+½`) com escolha automática de `#`/`b`, ajuste de tamanho de fonte, auto-scroll e alternância para modo só letra.
- **Busca instantânea entre hinários** — localiza hinos por número, índice cruzado (`LCI 29`, `HPD 130`, `CEG p.3`, `CNJE 12`), título, autores, tema litúrgico, trecho da letra e variações fonéticas comuns do português (`bencao`/`bensao`, `ph`/`f`, `ch`/`x`, `y`/`i`, `w`/`v`).
- **Lista de Culto (Repertório)** — monte a ordem dos hinos, salve localmente no navegador e compartilhe a lista inteira por um único link (`?repertorio=1,90-1,395`).
- **Funciona offline (PWA)** — pode ser instalado no celular, tablet ou notebook e mantém o índice, as cifras e as partituras já visitadas disponíveis sem conexão.
- **Atalhos de teclado** — pensado para uso rápido em palco/púlpito (`Home` índice, `/` busca, `←`/`→` anterior/próximo, `1`/`2`/`3` ou `C` alterna visualização, `D` modo escuro, `F` tela cheia, `?` ajuda).

---

## Por que esta estratégia?

As escolhas técnicas priorizam **confiabilidade no uso real**, **custo zero de operação** e **simplicidade de manutenção**:

- **Static-first + PWA (GitHub Pages + Workbox):** sem backend e sem custo de servidor; partituras usam `CacheFirst` e cifras/dados usam `StaleWhileRevalidate`.
- **SVGs vetoriais extraídos dos PDFs:** preservam a diagramação original em qualquer zoom, sem o custo de redigitar centenas de partituras.
- **ChordPro + ChordSheetJS:** cifras em texto plano permitem transposição em tempo real e reaproveitamento direto no modo só letra.
- **Busca no cliente (índice cruzado + fonética PT-BR + Fuse.js):** tolera erros de digitação sem latência nem servidor de busca.
- **Repertório em `localStorage` + URL:** persistência e compartilhamento sem login ou banco de dados.
- **Pipeline de OCR isolado em [`chordpro-ocr-skill`](https://github.com/VndrGrhrd/chordpro-ocr-skill):** mantém dependências pesadas de Python/PDF fora do app web e acelera o CI/CD.
- **Svelte 5 + TypeScript + Vite + Tailwind v4:** bundle enxuto com `svelte-check`, testes Jest e deploy automático no GitHub Actions.

---

## Arquitetura em alto nível

```mermaid
flowchart LR
  subgraph Offline["Pipeline Offline (Python)"]
    PDF["PDFs e fontes originais"] --> OCR["chordpro-ocr-skill\n(extração e validação ChordPro)"]
    OCR --> Assets["Assets estáticos versionados\ncatalog.json · cross_index.json · .cho · .svg/.png"]
  end

  subgraph CI["CI/CD (GitHub Actions)"]
    Check["svelte-check + Jest + vite build"]
  end

  subgraph Client["App Web (Svelte 5 + PWA)"]
    UI["Partitura · Cifra · Letra · Repertório"]
    Search["Busca híbrida\n(Exata + Fonética PT-BR + Fuse.js)"]
    SW["Service Worker (Workbox)\nCacheFirst / StaleWhileRevalidate"]
  end

  Assets --> Check
  Check -->|"GitHub Pages"| Client
  UI --> Search
  UI --> SW
```

---

## Escala atual do acervo

Números gerados diretamente a partir de `public/`:
- **998** hinos/entradas em `public/data/catalog.json` (incluindo os **642** do LCI e cruzamentos/cantos de **HPD**: 395, **CEG**: 116, **CONGRENAJE**: 63 e **wc3**: 248)
- **91** temas litúrgicos indexados
- **1.182** arquivos de cifra em formato ChordPro (`.cho`) em `public/chords/`
- **1.288** partituras vetoriais (`.svg`) e **101** rasterizadas (`.png`) em `public/scores/`

---

## Estrutura e próximos passos

- **Executar localmente, testar e atualizar dados:** [`DEVELOPMENT.md`](./DEVELOPMENT.md)
- **Pipeline reutilizável de OCR e validação ChordPro:** [`VndrGrhrd/chordpro-ocr-skill`](https://github.com/VndrGrhrd/chordpro-ocr-skill)
- **Deploy automatizado:** [`.github/workflows/deploy.yml`](./.github/workflows/deploy.yml)
