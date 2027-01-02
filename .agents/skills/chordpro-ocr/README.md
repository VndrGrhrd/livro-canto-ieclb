# ChordPro OCR

Skill reutilizável para converter cifras musicais e partituras cifradas (PDFs digitais, PDFs escaneados ou imagens) em arquivos ChordPro (`.cho`), incorporando os aprendizados do pipeline do **Livro de Canto da IECLB**.

## Estrutura
- `SKILL.md`: instruções principais com roteamento em 3 caminhos (letra cifrada digital, partitura cifrada digital e OCR de escaneados).
- `references/digital-scores-ieclb.md`: guia técnico de `pdftohtml -xml`, `<fontspec>` global, reagrupamento de acidentes musicais, reconciliação canônica e projeção silábica.
- `references/ocr-distrobox.md`: guia do ambiente `distrobox enter ocr` (`~/venvs/chordpro-ocr`), pré-processamento OpenCV, Tesseract TSV/hOCR e tabela de confusões comuns.
- `scripts/pt_syllabify.py`: separador silábico determinístico em PT-BR para alinhamento acorde→sílaba.
- `scripts/normalize_chords.py`: validação e normalização de notação brasileira (`7M`/`7+` → `maj7`, `°`/`º` → `dim`, `X4` → `Xsus4`).
- `scripts/validate_chords.sh`: validação sintática via `chordpro` CLI.
- `examples/Rude-cruz-LETRA-CIFRADA.pdf`: PDF digital de exemplo (letra cifrada).

## Uso rápido dos scripts
```bash
python3 scripts/pt_syllabify.py "seguir-te coração saúde"
python3 scripts/normalize_chords.py "C7M Dm7 G4 C° (A7)"
bash scripts/validate_chords.sh caminho/para/musica.cho
```

## Ambiente de OCR
Para PDFs escaneados ou imagens, ative o ambiente no Distrobox `ocr`:
```bash
distrobox enter ocr -- bash -lc 'source ~/venvs/chordpro-ocr/bin/activate && python3 --version'
```
