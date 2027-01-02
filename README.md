# Livro de Canto da IECLB — Web (Partituras SVG + Cifras + Letras)

Aplicação web estática (Svelte 5 + Vite + TypeScript + Tailwind CSS + ChordSheetJS + PWA) hospedada no GitHub Pages para consulta rápida dos 642 hinos do **Livro de Canto da IECLB - Harmonização a três vozes**.

## Recursos
- **Partituras em SVG vetorial** (extraídas via `pdf2svg`), com zoom, modo 1 ou 2 páginas e modo escuro;
- **Modo Cifra (ChordPro + ChordSheetJS)** com transposição de tom (`-½` / `+½`), tamanho de fonte, auto-scroll e modo só letra;
- **Modo Letra limpa** + **88 temas litúrgicos** + busca instantânea por número, título, autores, tema ou trecho da letra;
- **Lista de Culto (Repertório)** salva em `localStorage` e compartilhável por URL (`?repertorio=1,90-1,395`);
- **Atalhos de teclado:** `Home` (Índice), `/` (Busca), `←`/`→` (Anterior/Próximo), `1`/`2`/`3` ou `C` (Partitura/Cifra/Letra), `D` (Modo escuro), `F` (Tela cheia), `?` (Ajuda);
- **Offline (PWA)** com cache automático de índice, letras, cifras e partituras visitadas.

## Desenvolvimento local

```bash
npm install
npm run dev
```

## Extração de dados do PDF

Os scripts de extração e projeção de cifras (`chord_extractor`, `normalize_chords.py`, `pt_syllabify.py` e validação ChordPro) são mantidos no repositório da skill [`chordpro-ocr-skill`](https://github.com/VndrGrhrd/chordpro-ocr-skill). Clone-a localmente (ignorada pelo `.gitignore`) antes de rodar os scripts Python ou testes:

```bash
git clone https://github.com/VndrGrhrd/chordpro-ocr-skill.git .agents/skills/chordpro-ocr-skill
```

```bash
# Piloto rápido (10 hinos + multipáginas)
python3 scripts/build_dataset.py --sample 10

# Validação de sintaxe ChordPro
bash scripts/validate_chords.sh

# Extração completa (642 hinos / 795 SVGs)
python3 scripts/build_dataset.py

# Atualizar apenas catálogo/letras/temas (sem regerar SVGs nem cifras)
python3 scripts/build_dataset.py --skip-svg --skip-chords
```

## Testes e Build

```bash
npm run check
npm run test
npm run build
```
