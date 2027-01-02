# Referência: OCR de Cifras Escaneadas no Distrobox `ocr`

Receita para PDFs escaneados/imagem ou páginas sem camada de texto confiável, usando o ambiente Linux/Distrobox configurado para OCR.

## Ambiente instalado (`distrobox enter ocr`)

### Ferramentas de sistema (APT)
- **Tesseract OCR**: motor de reconhecimento óptico de caracteres
  - `tesseract-ocr-por` (português — principal)
  - `tesseract-ocr-eng` (inglês)
  - `tesseract-ocr-deu` (alemão)
  - `tesseract-ocr-lat` (latim)
  - `tesseract-ocr-osd` (orientação e detecção de layout)
- **Poppler Utils**: `pdftotext`, `pdftoppm`, `pdfinfo` (e `pdftohtml` para PDFs digitais)
- **ImageMagick**: manipulação e conversão de imagens
- **Python 3 + venv**, **OpenCV**, **NumPy**, **Pillow**

### Ambiente virtual Python (`~/venvs/chordpro-ocr`)
- `pytesseract 0.3.13`
- `pdf2image 1.17.1`

### Ativação rápida

```bash
distrobox enter ocr -- bash -lc '
  source ~/venvs/chordpro-ocr/bin/activate
  tesseract --version | head -n 1
  tesseract --list-langs
  python3 -c "import cv2, numpy, PIL, pytesseract, pdf2image; print(\"OK\")"
'
```

## Passo 1: Renderizar páginas em alta resolução

Comece em **300 DPI**; aumente para **400 DPI** se os acordes, acidentes (`#`/`b`) ou números de extensão (`7`, `9`, `4`) forem pequenos.

```bash
pdftoppm -png -r 300 entrada.pdf work/page
```

Evite cortes automáticos agressivos que possam remover acordes nas margens ou cabeçalhos de seção.

## Passo 2: Pré-processar cada página (OpenCV)

Gere imagens intermediárias sem substituir o original:
1. Converta para escala de cinza.
2. Corrija rotação/inclinação (**deskew**) quando o ângulo detectado for relevante (ex.: `> 0.3°`).
3. Reduza ruído leve (ex.: `medianBlur` suave ou `fastNlMeansDenoising`) **sem apagar hastes finas, sustenidos (`#`), bemóis (`b`), barras (`/`) ou números sobrescritos**.
4. Aplique limiarização adaptativa ou ajuste de contraste **apenas quando melhorar a leitura** (compare o TSV antes e depois em caso de dúvida).

## Passo 3: Executar Tesseract com coordenadas (TSV / hOCR)

**Nunca use apenas saída TXT** — ela descarta as coordenadas `(left, top, width, height)` essenciais para associar cada acorde à palavra/sílaba.

```bash
tesseract work/page-1.png work/page-1 -l por+eng --psm 6 tsv
# Opcional para depuração visual:
tesseract work/page-1.png work/page-1 -l por+eng --psm 6 hocr
```

Dicas de `--psm`:
- `--psm 6`: bloco uniforme de texto (bom padrão para letra cifrada em uma coluna).
- `--psm 4`: coluna única com tamanhos variados (útil quando há título, créditos e cifras).
- `--psm 3`: segmentação automática completa (teste em uma segunda passagem se `--psm 6` misturar colunas ou estrofes).
- Para páginas com hinos em alemão/latim (ex.: hinários históricos), adicione `deu` ou `lat` em `-l por+deu+lat`.

## Passo 4: Reconstruir linhas e associar acordes

1. Agrupe tokens TSV por `top`/`left` com tolerância vertical proporcional à altura mediana das linhas.
2. Separe linhas de **cifras** de linhas de **letras** combinando:
   - proporção de tokens que casam com gramática musical (`A–G`, `#`, `b`, `m`, `M`, `maj`, `dim`, `aug`, `sus`, `add`, extensões `2/4/5/6/7/9/11/13`, baixos `/X`);
   - posição relativa (cifra imediatamente acima de uma linha de letra);
   - exclusão de palavras curtas isoladas em contexto de letra (`A`, `E`, `O`, `À`, `É`) e numeração de estrofe/página.
3. Converta a coordenada `left` de cada acorde para a posição correspondente na linha de letra e aplique `snap_to_syllable_start` de `scripts/pt_syllabify.py`.
4. Normalize a notação brasileira com `scripts/normalize_chords.py` quando o destino for `chordpro` CLI / `ChordSheetJS`.

## Confusões clássicas de OCR em cifras (conferir sempre!)

| Leitura OCR | Provável real | Onde ocorre |
|---|---|---|
| `8`, `R`, `E` | `B` | Raiz de acorde com fonte fina ou borrada |
| `0`, `O` | `D` | Acordes `D`, `Dm`, `D7` |
| `C` ↔ `G` | `G` ↔ `C` | Resolução insuficiente ou binarização agressiva |
| `H`, `t`, `+`, `f` | `#` | Sustenidos pequenos em `F#m`, `C#`, `G#7` |
| `6`, `h`, `l` | `b` | Bemóis em `Bb`, `Eb`, `Ab` |
| `m` ↔ `M` | `m` ↔ `maj`/`M` | Diferenciação crítico entre menor e maior/7M |
| `1`, `l`, `I` | `/` ou `|` | Barras de inversão (`G/B`, `D/F#`) ou ritornelo |
| `7M` / `7+` / `°` | `maj7` / `dim` | Normalizar conforme `scripts/normalize_chords.py` |

## Passo 5: Registrar incertezas

Para qualquer token com baixa confiança Tesseract (ex.: `conf < 65`) ou ambiguidade entre cifra e letra, registre no arquivo `*_revisao.txt`:
- página;
- número/trecho da linha;
- leitura atual e alternativa provável;
- motivo da dúvida (baixa confiança, acidente ambíguo, desalinhamento horizontal).
