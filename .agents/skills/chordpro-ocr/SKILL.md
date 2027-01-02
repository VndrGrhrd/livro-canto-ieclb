---
name: chordpro-ocr
description: Use quando precisar converter cifras musicais, hinos ou partituras cifradas (PDFs digitais, PDFs escaneados ou imagens PNG/JPG/TIFF) em arquivos ChordPro (.cho), preservando o alinhamento acorde→sílaba, normalizando notação brasileira e validando a sintaxe com chordpro CLI.
---

# Skill: PDF / OCR de Cifras e Partituras para ChordPro

Converte cifras musicais e hinários (digitais ou escaneados) em arquivos ChordPro (`.cho`) preservando letra, pontuação, nomes/alterações de acordes, alinhamento horizontal acorde→sílaba, estrutura de seções e indicações de revisão.

**Princípio central:** nunca trate cifra ou partitura como texto corrido. Sempre inspecione se o PDF possui texto selecionável antes de acionar OCR — **PDF digital usa coordenadas XML exatas (`pdftohtml -xml`), não Tesseract.**

## Roteamento rápido (3 caminhos)

| Tipo de entrada | Como identificar | Motor recomendado | Referência |
|---|---|---|---|
| **A. Letra cifrada digital** (ex.: PDF digital `Rude-cruz-LETRA-CIFRADA.pdf`, local) | `pdftotext` retorna letra e acordes em linhas alternadas | `pdftohtml -xml -stdout` + alinhamento por `left`/`width` + `scripts/pt_syllabify.py` | [digital-scores-ieclb.md](references/digital-scores-ieclb.md) |
| **B. Partitura cifrada digital** (ex.: Livro de Canto da IECLB) | `pdftotext` retorna sílabas hifenizadas, glifos musicais e acordes acima da pauta | `pdftohtml -xml -stdout` com mapa global de `<fontspec>`, detecção de pautas e reagrupamento de acidentes | [digital-scores-ieclb.md](references/digital-scores-ieclb.md) |
| **C. PDF escaneado ou imagem** (PNG/JPG/JPEG/TIFF) | `pdftotext` vazio, ilegível ou arquivo é imagem | `pdftoppm` (300–400 DPI) + OpenCV + Tesseract TSV/hOCR no Distrobox `ocr` | [ocr-distrobox.md](references/ocr-distrobox.md) |

## Entradas e ambiente

Aceite PDF (1 ou várias páginas), PNG, JPG, JPEG ou TIFF.

- **No host:** `chordpro` CLI (validação sintática), Poppler (`pdfinfo`, `pdftotext`, `pdftohtml`, `pdftoppm`), `python3`.
- **Para OCR (Distrobox `ocr`):** `distrobox enter ocr` com venv `~/venvs/chordpro-ocr` contendo `pytesseract 0.3.13`, `pdf2image 1.17.1`, Tesseract OCR (`por`, `eng`, `deu`, `lat`, `osd`), Poppler Utils, ImageMagick, OpenCV, NumPy e Pillow.

Caso tenha um PDF digital local do **Tipo A** (fontes proporcionais como `Verdana`, **não** escaneado), use-o para validar o fluxo (PDFs de exemplo ficam fora do repositório via `.gitignore`).

## Fluxo obrigatório

### 1. Inspecionar a entrada
- Rode `pdfinfo` e `pdftotext -layout` para checar nº de páginas, dimensões, rotação e se há texto selecionável confiável.
- Classifique no roteamento A, B ou C acima.
- Preserve o arquivo original intacto; gere artefatos intermediários em pasta de trabalho separada.

### 2. Extrair texto e coordenadas
- **Caminho A / B (PDF digital):** execute `pdftohtml -xml -stdout entrada.pdf`.
  - Acumule `<fontspec id="N">` **globalmente entre todas as páginas** (o `pdftohtml` declara cada fonte apenas na primeira página em que aparece).
  - Não use `pdftotext -layout` sozinho para alinhar fontes proporcionais — ele desloca os acordes em relação às sílabas.
  - Em partituras (Tipo B), leia [references/digital-scores-ieclb.md](references/digital-scores-ieclb.md) para separar pautas, acidentes em fontes musicais (`#`, `b`), extensões menores (`7`, `sus4`), números de compasso e fontes de duplo papel.
- **Caminho C (escaneado/imagem):** siga [references/ocr-distrobox.md](references/ocr-distrobox.md) dentro de `distrobox enter ocr` (`source ~/venvs/chordpro-ocr/bin/activate`).
  - Renderize a 300 DPI (400 DPI se cifras/acidentes forem pequenos).
  - Use saída **TSV** (ou hOCR), nunca somente TXT.

### 3. Reconstruir linhas, acordes e alinhamento silábico
- Agrupe tokens por proximidade vertical (`Δy` proporcional à altura da linha).
- Classifique acordes combinando **posição relativa + gramática musical** (`scripts/normalize_chords.py`: `is_chord_token`), nunca apenas tamanho de fonte. Não trate `A`, `E`, `O` isolados em linha de letra como acordes.
- Reagrupe acordes fragmentados (`F` + `#` + `m` → `F#m`, `G` + `/D` → `G/D`, `A` + `7` → `A7`).
- Mapeie cada acorde à posição horizontal na linha de letra e faça **snap para o início da sílaba** com `scripts/pt_syllabify.py` (`snap_to_syllable_start`). Nunca insira `[Acorde]` no meio de dígrafos (`ch`, `lh`, `nh`), ditongos nasais (`ão`, `ãe`, `õe`) ou após espaço.
- Preserve hífens enclíticos (`seguir-te`, `parti-lo`) e repetições (`//: ... ://`).
- **Sem quebras de linha no meio de palavras nem números de estrofe órfãos:** quando a quebra de pauta/sistema partir uma palavra (ex.: `per` / `[G]dão.` → `per[G]dão.`), reúna as duas linhas validando `wa + wb` contra a letra canônica/próprio hino (ou, no pós-processamento em lote, contra um vocabulário PT-BR amplo para pares claros como `a|mamos`, `con|forto`, `nin|guém`), mantendo cada `[Acorde]` na sua sílaba. Nunca quebre linha logo após numeração de estrofe (`1.\n...` → `1. ...`), e re-quebre linhas muito longas apenas em pontuação poética (`. `, `! `, `? `).
- **Quebras de verso, espaçamento e normas gramaticais PT-BR:** revise os versos para garantir que não haja:
  - espaços extras no início/fim de linha (indentação desalinhada) ou múltiplos espaços consecutivos;
  - espaço antes de pontuação (`,`, `.`, `;`, `:`, `!`, `?`);
  - palavras coladas ou separadas indevidamente pelo PDF/OCR;
  - maiúsculas/minúsculas inconsistentes em início de verso ou após pontuação final;
  - quebras de verso artificiais deixando artigo, preposição ou conjunção isolados no fim da linha (prefira quebras poéticas naturais).

### 4. Reconciliação e projeção (quando aplicável)
- **Fonte canônica de letra (opcional):** se o usuário fornecer uma fonte oficial (ex.: JSON de letras de hinário), reconcilie os acordes do PDF sobre o texto canônico via `difflib.SequenceMatcher` (texto normalizado) + snap silábico. Isso preserva quebras poéticas, acentuação e corrige erros tipográficos do PDF. Se a similaridade for baixa, **não force** — sinalize divergência.
- **Edições irmãs / versões paralelas como referência (opcional):** quando um mesmo hino existir em mais de uma edição ou coleção já revisada (ex.: versões **LCI**, **HPD** ou cancioneiros equivalentes), use-as como referência para conferir quebras de verso, pontuação e grafia segundo as normas do PT-BR — mantendo fidelidade à letra efetivamente presente no documento de origem (sem inventar estrofes ausentes).
- **Projeção silábica em estrofes extras sem cifra:** quando o documento cifra apenas as primeiras estrofes sob a pauta e traz as demais sem cifra no rodapé, projete os acordes pelo molde silábico da 1ª estrofe cifrada usando `scripts/pt_syllabify.py`. **Sempre** registre quais estrofes foram projetadas no relatório/meta (ex.: `stanzas_projected:4,5,6`) e reduza a confiança se a métrica divergir.

### 5. Reconhecer estrutura e normalizar acordes
- Identifique título, autoria/arranjo, tonalidade (priorize o último acorde da cadência final quando houver cifras), estrofes, refrão/estribilho e marcações de repetição (`(Estr.)`, `Refrão`).
- Use diretivas ChordPro padrão:
  - `{title: ...}`
  - `{subtitle: ...}` / `{artist: ...}` / `{composer: ...}` (somente se presentes)
  - `{key: ...}` (somente se determinável)
  - `{start_of_chorus}` / `{comment: Refrão}` / `{end_of_chorus}`
  - `{meta: status draft}` (rascunho gerado automaticamente) → `{meta: status reviewed}` (revisado manualmente e **protegido contra sobrescrita** em lotes e scripts de pós-processamento)
- **Normalização brasileira padrão** (compatível com `chordpro` CLI e `ChordSheetJS`): execute `python3 scripts/normalize_chords.py --file musica.cho --in-place` para converter:
  - `7M` / `7+` → `maj7`
  - `°` / `º` → `dim`
  - `X4` (ex.: `G4`, `D4`) → `Xsus4`
  - `(G7)` → `G7`
  (Se o usuário pedir explicitamente para preservar a notação original, pule a normalização.)

### 6. Validar em duas camadas + sintaxe ChordPro
1. **Sintaxe ChordPro (obrigatória):**
   ```bash
   bash scripts/validate_chords.sh path/to/musica.cho
   # ou para um diretório inteiro:
   bash scripts/validate_chords.sh path/to/chords-dir
   ```
   Deve encerrar com `0 failed`.
2. **Textual:** confira acentos, pontuação, palavras omitidas/duplicadas e confusões típicas de OCR (`B`/`8`, `D`/`0`, `C`/`G`, `#`/`b`, `m`/`M`, `/` vs `1`/`l`).
3. **Espacial:** confira se cada acorde está imediatamente antes da sílaba/palavra correta, especialmente em linhas com múltiplos acordes ou acordes no início/fim da linha.
4. **Visual / pós-integração (quando exibido em site ou app):** o `validate_chords.sh` valida apenas sintaxe ChordPro — ele **não detecta** quebras de linha ruins, indentação desalinhada nem acordes deslocados na renderização final. Sempre inspecione uma amostra renderizada (ou prints enviados pelo usuário) antes de encerrar.

### 7. Exportar partitura visual (SVG preferencial, PNG fallback)
- Para cada página do PDF de origem, exporte com o **mesmo `stem`** do arquivo `.cho` (`<stem>-p1.svg`, `<stem>-p2.svg`…):
  - **PDF digital vetorial:** use `pdf2svg entrada.pdf <stem>-p<N>.svg <N>` (fallback: `pdftocairo -svg`).
  - **PDF escaneado ou partitura rasterizada** (ex.: CorelDRAW com imagem embutida): use `pdftoppm -png -r 180 -singlefile -f <N> -l <N> entrada.pdf <stem>-p<N>` (gera `.png` nítido e muito mais leve que SVG com bitmap embutido).

## Regras de integridade

1. **Confiabilidade mínima (> 90%) e acionamento do usuário:** o arquivo `.cho` só é considerado aprovado automaticamente quando sua pontuação de confiabilidade for **superior a 90%** (`score > 0.90`). Se a confiabilidade for `≤ 90%`, **acione o usuário imediatamente** apresentando o arquivo/música, o `score`, a página/linha e os motivos da queda de confiança — **não** promova o arquivo a `reviewed`/definitivo sem aprovação ou revisão do usuário (mantenha `{meta: status draft}`).
2. Nunca invente ou complete letra ausente por memória/pesquisa externa. Só use letra externa quando o usuário fornecer uma fonte canônica autorizada.
3. Nunca deduza um acorde pela harmonia esperada. Projeção silábica só reutiliza acordes **já presentes** em estrofe cifrada do mesmo hino/música e deve ser explicitamente sinalizada.
4. A página original (PDF/imagem) é a fonte de verdade; o OCR e as heurísticas são hipóteses.
5. Em caso de ambiguidade entre dois acordes, mantenha a leitura mais provável e sinalize a alternativa para revisão.
6. Em lotes e scripts de pós-processamento, **nunca sobrescreva** arquivos `.cho` já revisados manualmente (marcados com `{meta: status reviewed}` ou sem `{meta: status draft}`), salvo `--force` explícito.
7. Não declare conversão perfeita sem revisão visual.

## Erros comuns

| Erro | Causa | Correção |
|---|---|---|
| Acordes deslocados em PDF digital | Uso de `pdftotext -layout` em fonte proporcional | Usar `pdftohtml -xml` com coordenadas `left`/`width` |
| Estrofes misturadas lado a lado | PDF de 2 colunas lido por linha inteira | Segmentar colunas por coordenada `left` antes de parear cifra/letra |
| Hífens silábicos soltos no `.cho` | Sílabas de partitura não reagrupadas | Juntar sílabas de partitura em palavras naturais (preservar hífens enclíticos como `seguir-te`) |
| Fonte desconhecida a partir da pág. 2 | `<fontspec>` reiniciado por página | Acumular mapa global de `<fontspec>` entre páginas |
| `F#m` virou `F` e `m` soltos | `#` está em fonte musical separada | Reagrupar tokens adjacentes na mesma linha de base |
| Letra compacta virou acorde (ex.: LCI 641) | Classificação só por tamanho de fonte | Combinar posição relativa à pauta + gramática de acorde |
| `[G]` no meio de `ch`/`lh`/`nh`/`ão` | Inserção por offset bruto de caractere | Aplicar `snap_to_syllable_start` (`scripts/pt_syllabify.py`) |
| `chordpro` CLI rejeita `C7M` ou `C°` | Notação brasileira não padrão | Rodar `python3 scripts/normalize_chords.py` |
| Sobrescrita de revisão manual | Reexecução do lote sem checar status | Checar `{meta: status draft}` antes de gravar |
| Palavra partida entre linhas (`per` / `[G]dão.`) | Quebra de sistema/pauta no PDF copiada direto | Reunir fragmentos validando `wa + wb` na letra canônica e re-quebrar só em pontuação poética |
| Número de estrofe isolado (`1.\nAqui...`) | Regex de quebra de frase após `. ` sem excluir `\d+\.` | Usar lookbehind `(?<!\b\d)` ao dividir frases |
| Partitura visual não exportada ou SVG gigante | Esqueceu `pdf2svg` ou usou SVG em página raster | Exportar `<stem>-p<N>.svg` em digitais e `.png` (180 DPI) em escaneados/raster |
| Indentação torta, espaço antes de pontuação ou palavra colada | Ruído de extração/edição sem passo de revisão gramatical PT-BR | Remover espaços excedentes, corrigir pontuação/capitalização e revisar ortografia PT-BR |
| Verso truncado ou juntado em linha gigante | Quebra de linha do PDF copiada sem checar ritmo poético | Re-quebrar em pausas poéticas naturais; usar versões irmãs (ex.: LCI/HPD) como referência |

## Entregáveis por conversão

- `nome-da-musica.cho`: arquivo ChordPro em UTF-8;
- `nome-da-musica-p1.svg` (ou `.png` para escaneados/raster): página(s) visual(is) da partitura;
- `nome-da-musica_ocr.tsv` (quando caminho C / OCR) ou XML de extração (opcional para auditoria);
- `nome-da-musica_revisao.txt` (ou relatório JSON/CSV em lotes): `confidence` (`high`/`medium`/`low`), `all_stanzas_chorded`, estrofes projetadas e dúvidas com página/linha/motivo.

Se o usuário pedir apenas o `.cho`, entregue o arquivo final e informe brevemente as incertezas relevantes.

## Scripts e referências embutidos

- `scripts/pt_syllabify.py` — separador silábico PT-BR (`syllabify_word`, `syllabify_line_with_spans`, `snap_to_syllable_start`).
- `scripts/normalize_chords.py` — validador regex e normalizador de acordes brasileiros para ChordPro CLI / ChordSheetJS.
- `scripts/validate_chords.sh` — validação sintática em arquivo único ou lote via `chordpro` CLI.
- `scripts/chord_extractor/` — motor Python completo e reutilizável (`pdf_parser.py`, `pdf_aligner.py`, `lyrics_reconciler.py`, `stanza_projector.py`, `chordpro_formatter.py`, `confidence_report.py`, `pt_syllabify.py`).
- `references/digital-scores-ieclb.md` — extração via `pdftohtml -xml`, partituras, reconciliação canônica e projeção silábica.
- `references/ocr-distrobox.md` — execução de OCR no Distrobox `ocr` (`~/venvs/chordpro-ocr`), pré-processamento e confusões de Tesseract.
