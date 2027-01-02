# Desenvolvimento Local e Pipeline de Dados

Guia técnico para clonar, executar, testar e atualizar o acervo do **Livro de Canto da IECLB**.

> Procurando a visão geral do produto e as decisões de arquitetura? Volte para o [`README.md`](./README.md).

---

## Pré-requisitos

- **Node.js 22** (mesma versão usada no CI) e **npm**
- **Python 3** (apenas se for executar os scripts de extração/atualização do dataset)
- Ferramentas de PDF/OCR indicadas em [`chordpro-ocr-skill`](https://github.com/VndrGrhrd/chordpro-ocr-skill) (apenas para regerar SVGs e cifras)

---

## Clonar e rodar localmente

```bash
git clone https://github.com/VndrGrhrd/livro-canto-ieclb.git
cd livro-canto-ieclb
npm install
npm run dev
```

Para inspecionar o build de produção localmente:

```bash
npm run build
npm run preview
```

---

## Estrutura do repositório

```text
livro-canto-ieclb/
├── .github/workflows/deploy.yml  # CI/CD: check, test, build e deploy no GitHub Pages
├── public/
│   ├── chords/                   # 1.182 cifras em formato ChordPro (.cho)
│   ├── data/                     # catalog.json, lyrics.json, cross_index.json e relatórios
│   ├── downloads/                # PDF com índice servido pelo app
│   └── scores/                   # 1.288 SVGs e 101 PNGs de partituras
├── scripts/                      # Scripts Python de catálogo, índice cruzado e validação
└── src/
    ├── components/               # Viewers (Score, Chord, Lyrics), busca, repertório e navegação
    └── lib/                      # Busca fonética/Fuse.js, parser/transposição ChordPro, router e stores
```

---

## Testes, type check e build

```bash
npm run check          # Type check com svelte-check + tsconfig.json
npm run test           # Testes unitários com Jest
npm run test:watch     # Modo watch
npm run test:coverage  # Cobertura de testes
npm run build          # Gera o bundle de produção em ./dist
```

---

## Extração e atualização do dataset

Os scripts de extração e projeção de cifras (`chord_extractor`, `normalize_chords.py`, `pt_syllabify.py` e validação ChordPro) são mantidos no repositório da skill [`chordpro-ocr-skill`](https://github.com/VndrGrhrd/chordpro-ocr-skill).

Clone a skill localmente (o diretório é ignorado pelo `.gitignore`) antes de rodar os scripts Python:

```bash
git clone https://github.com/VndrGrhrd/chordpro-ocr-skill.git .agents/skills/chordpro-ocr-skill
```

Comandos principais:

```bash
# Piloto rápido (10 hinos + multipáginas)
python3 scripts/build_dataset.py --sample 10

# Validação de sintaxe ChordPro
bash scripts/validate_chords.sh

# Extração completa do PDF (SVGs + cifras + catálogo)
python3 scripts/build_dataset.py

# Atualizar apenas catálogo/letras/temas (sem regerar SVGs nem cifras)
python3 scripts/build_dataset.py --skip-svg --skip-chords
```

---

## Deploy

O deploy é feito automaticamente pelo workflow [`.github/workflows/deploy.yml`](./.github/workflows/deploy.yml) em todo push para a branch `main` (ou disparo manual via `workflow_dispatch`):

1. `npm ci`
2. `npm run check`
3. `npm run test`
4. `VITE_BASE_PATH='/livro-canto-ieclb/' npm run build`
5. Upload e publicação da pasta `./dist` no GitHub Pages
