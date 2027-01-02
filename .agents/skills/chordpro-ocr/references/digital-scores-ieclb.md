# Referência: PDFs Digitais e Partituras Cifradas (`pdftohtml -xml`)

Guia técnico consolidado para extração determinística de cifras em PDFs com camada de texto selecionável (tanto **letras cifradas** quanto **partituras cifradas** como o Livro de Canto da IECLB).

## Por que `pdftohtml -xml` em vez de `pdftotext` ou OCR

- `pdftotext -layout` perde coordenadas exatas em fontes **proporcionais** (ex.: Verdana, Helvetica). O espaçamento em colunas de caracteres desloca os acordes em relação às sílabas.
- SVGs gerados por `pdf2svg` costumam converter glifos em curvas `<path>` sem `<text>`, inviabilizando leitura textual.
- `pdftohtml -xml -stdout` (Poppler) retorna coordenadas exatas (`top`, `left`, `width`, `height`), `font` ID, flags `<i>`/`<b>` e processa centenas de páginas em poucos segundos.

```bash
pdftohtml -xml -stdout entrada.pdf > pagina.xml
# Intervalo de páginas:
pdftohtml -xml -stdout -f 10 -l 12 entrada.pdf > trecho.xml
```

## Armadilha crítica: `<fontspec>` global entre páginas

O `pdftohtml -xml` declara cada `<fontspec id="N" ...>` **apenas na primeira página em que a fonte aparece**. Páginas seguintes referenciam o mesmo `id` sem redeclarar.

**Regra:** sempre acumule um dicionário global `fontspecs[id] = (family, size)` ao percorrer as `<page>` em ordem. Nunca reinicie o mapa por página.

## Tipo A: Letra cifrada digital (ex.: `Rude-cruz-LETRA-CIFRADA.pdf`)

Características:
- Linhas alternadas: linha de acordes acima da linha de letra.
- Pode usar fonte proporcional (ex.: `Verdana` regular para acordes, `Verdana,Bold` para versos, `Verdana,BoldItalic` para refrão).
- Rótulos de seção entre parênteses ou itálico: `(Estribilho)`, `(Estr.)`, `Refrão:`.

Algoritmo de alinhamento horizontal:
1. **Detecte colunas primeiro** (agrupe nós `<text>` pela coordenada `left` antes de agrupar linhas verticais). PDFs em 2 colunas (ex.: `HPD-18-Louvado-sejas-o-Jesus-LETRA-CIFRADA.pdf`) têm estrofes lado a lado — `pdftotext -layout` mistura ambas na mesma linha.
2. Classifique cada linha horizontal dentro da sua coluna (`Δtop <= 5px`) como **cifra**, **letra**, **rótulo de seção** ou **metadado/cabeçalho**.
3. Para uma linha de cifra com **múltiplos acordes num único `<text>`** (muito comum em PDFs gerados pelo Word/PrimoPDF):
   - Estime a posição horizontal `x` de cada acorde usando a largura total do nó `<text>` proporcionalmente ao offset de caractere (ou renderize a página em imagem se houver mistura de fontes/tabs).
4. Para cada linha de letra, mapeie cada acorde `(x_left)` para o índice de caractere correspondente via interpolação proporcional (ou bboxes por token), e faça **snap para o início da sílaba** usando `scripts/pt_syllabify.py`.
5. Se o título não aparecer no corpo da página (ex.: apenas `CS I 36`), verifique os metadados do `pdfinfo` (`Title`) e sinalize a origem no relatório de revisão.
6. Detecte `{start_of_chorus}` / `{end_of_chorus}` quando houver rótulo (`Refrão`, `Estribilho`, `Coro`) ou mudança consistente de estilo (ex.: `BoldItalic`). Preserve marcações curtas de repetição como `(Estr.)` como `{comment: Refrão}` ou comentário inline fiel ao original.

## Tipo B: Partitura cifrada digital (ex.: Livro de Canto da IECLB)

Características observadas em partituras editoradas:

| Fonte / Padrão | Papel típico no PDF | Tratamento |
|---|---|---|
| Fontes musicais (`Musi*`, `Sonata*`, `TTxxxxt00` tamanho ≥ 24) | Pautas (`===`), claves, notas, barras | Usar `===` para delimitar sistemas musicais; descartar os demais glifos |
| Fontes musicais tamanho ~18–22 | Acidentes de cifras (`#`, `b`) | Reagrupar com a raiz adjacente (ex.: `F` + `#` + `m` → `F#m`) |
| `Helvetica` / `Times` ~13–14 | Raiz/qualidade de acordes (e ocasionalmente letra compacta) | Validar por posição vertical (acima da pauta) + gramática de acorde |
| `Helvetica` ~10 | Extensões sobrescritas/menores (`7`, `4`, `9`, `sus4`) | Anexar ao acorde imediatamente à esquerda (`gap <= 10px`) |
| `Helvetica` ~15 normal | Sílabas de versos e estrofes extras no rodapé | Agrupar em faixas horizontais (`Δy <= 6px`) |
| `Helvetica` ~15 itálico `<i>` | Letra de refrão / estribilho | Marcar `is_italic=True` como indício forte de chorus |
| `Helvetica` ~16 | Rótulos de seção (`Refrão`, `Fim`, `Coda`) | Converter para diretiva/comentário de seção |
| `TTxxxxt00` tamanho ≤ 13 | Números de compasso | Descartar |
| `Times` Bold ~18 | Casas de ritornelo (`1.`, `2.`) | Diferenciar de número de estrofe pela fonte e posição acima da pauta |

### Caso especial: fonte de duplo papel

Em hinos muito densos, a 1ª estrofe pode usar o mesmo tamanho de fonte das cifras (ex.: `Helvetica 13`). **Nunca** classifique acordes apenas por fonte/tamanho: combine:
1. **Posição vertical** em relação ao topo da pauta (`staff_top`);
2. **Gramática de acorde** (regex estrita de cifras);
3. **Contexto horizontal** (palavras comuns como `A`, `E`, `O` isoladas numa linha de letra não são acordes).

### Reagrupamento de acordes fragmentados

Partituras costumam quebrar acordes em vários `<text>` separados:
- `F` (`Helvetica 13`) + `#` (`TTxxxxt00 21`) + `m` (`Helvetica 13`) → `F#m`
- `D` + `sus4` ou `A` + `7` → `Dsus4`, `A7`
- `G` + `/D` ou `G` + `/` + `D` → `G/D`
- `(` + `E7` + `)` → `(E7)`

Use tolerância de `gap` horizontal proporcional à altura da fonte e mantenha o alinhamento vertical próximo da linha de base da raiz.

## Alinhamento acorde → sílaba

1. Agrupe tokens de letra por linha abaixo de cada pauta (`Δy <= 6px`).
2. Para cada acorde em um sistema, encontre a sílaba mais próxima pelo eixo horizontal (`x_left` ou `x_center`, verificando o início da sílaba).
3. Trate múltiplos acordes sobre a mesma sílaba ou melisma preservando a ordem esquerda→direita.
4. Use `scripts/pt_syllabify.py` (`snap_to_syllable_start`) para nunca inserir `[Acorde]` no meio de dígrafos (`ch`, `lh`, `nh`), ditongos nasais (`ão`, `ãe`, `õe`) ou após espaço.
5. Preserve hífens enclíticos (`seguir-te`, `parti-lo`).

## Reconciliação com fonte canônica de letra (opcional)

Quando o usuário fornecer uma fonte canônica autorizada (ex.: `lci-hinos.json`):
1. Mapeie cada seção extraída do PDF à seção canônica por número de estrofe ou similaridade textual.
2. Normalize ambos os lados (sem acento/pontuação/caixa) e alinhe com `difflib.SequenceMatcher`.
3. Transfira cada `[Acorde]` do fluxo do PDF para o índice exato na linha canônica e ajuste para o início da sílaba via `pt_syllabify.py`.
4. Benefícios: preserva quebras de verso poéticas, acentuação oficial, hífens enclíticos, sinais de repetição (`//: ... ://`) e corrige erros tipográficos presentes no próprio PDF (ex.: `tragalho` → `trabalho`).
5. **Regra:** se a similaridade ficar baixa ou não houver correspondência (ex.: número catalogado com outra letra), **não force o alinhamento** — sinalize como `low` / divergência para revisão manual.

## Projeção silábica em estrofes extras sem cifra

Hinários frequentemente cifram apenas as primeiras estrofes sob a pauta e imprimem as demais apenas em texto no rodapé (muitas vezes em colunas):
1. Construa um molde melódico-harmônico a partir da 1ª estrofe cifrada (ou consenso das estrofes cifradas): para cada linha `L`, registre `(acorde, índice_sílaba, total_sílabas_linha, início_de_palavra)`.
2. Silabifique a estrofe alvo com `pt_syllabify.py`.
3. Projete cada acorde na sílaba equivalente (mapeamento direto quando a contagem coincide; proporcional com snap para início de sílaba quando difere).
4. **Sinalização obrigatória:** sempre registre no relatório/meta quais estrofes foram projetadas (ex.: `stanzas_projected:4,5,6`) e penalize a confiança quando houver divergência no número de versos ou de sílabas por verso.

## Detecção de tonalidade (`{key: ...}`)

Priorize o último acorde da cadência final (normalizando baixos `G/D` → `G` e extensões `G7` → `G` quando apropriado), usando fallback para a armadura de clave apenas se necessário. Se não houver cifras no PDF (ex.: cânticos litúrgicos, cânones sem cifra impressa), não invente tonalidade.

## Relatório de confiança

Ao processar lotes, gere JSON/CSV com:
- `confidence`: `high` (`score > 0.90` — aprovado automaticamente) | `medium` (`≤ 0.90`, requer revisão) | `low` (divergência grave ou sem cifras)
- `score`: `0.0–1.0` — **critério obrigatório: apenas arquivos com `score > 0.90` (> 90%) são aprovados sem revisão manual**
- `all_stanzas_chorded`: `true` | `false`
- `uncifred_stanzas`: lista de estrofes sem cifra
- `reasons`: códigos explícitos (ex.: `no_chords_in_pdf`, `stanzas_projected:4,5,6`, `incomplete_stanza_coverage`, `low_text_similarity`, `unmatched_section`, `chordpro_validation_error`).

## Proteção contra sobrescrita manual

Em reexecuções em lote, verifique `{meta: status draft}` (ou marcador equivalente). Se um arquivo `.cho` já foi revisado manualmente (ex.: `status reviewed` ou marcador `draft` removido), **nunca sobrescreva** sem `--force` explícito.
