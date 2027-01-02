"""Unit tests for the LCI ChordPro extraction pipeline."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
SKILL_SCRIPTS = SCRIPTS_DIR.parent / ".agents" / "skills" / "chordpro-ocr-skill" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

from chord_extractor import extract_hymn_from_xml_pages, load_pdf_xml_cache
from chord_extractor.chordpro_formatter import sanitize_chord_for_chordpro
from chord_extractor.pt_syllabify import syllabify_word

REPO_ROOT = SCRIPTS_DIR.parent
PDF_PATH = REPO_ROOT.parent / "Livro de Canto da IECLB - Harmonização a três vozes.pdf"
LYRICS_PATH = REPO_ROOT.parent / "webcrap-livro-canto" / "output" / "lci-hinos.json"


class TestPortugueseSyllabifier(unittest.TestCase):
    def test_basic_words(self):
        self.assertEqual(syllabify_word("Aqui"), ["A", "qui"])
        self.assertEqual(syllabify_word("palavra"), ["pa", "la", "vra"])
        self.assertEqual(syllabify_word("salvação"), ["sal", "va", "ção"])
        self.assertEqual(syllabify_word("alegria"), ["a", "le", "gria"])

    def test_hiatus_and_digraphs(self):
        self.assertEqual(syllabify_word("saúde"), ["sa", "ú", "de"])
        self.assertEqual(syllabify_word("Senhor"), ["Se", "nhor"])
        self.assertEqual(syllabify_word("terra"), ["ter", "ra"])
        self.assertEqual(syllabify_word("quero"), ["que", "ro"])

    def test_enclitic_hyphens_preserved(self):
        self.assertEqual(syllabify_word("seguir-te"), ["se", "guir", "-te"])
        self.assertEqual(syllabify_word("parti-lo"), ["par", "ti", "-lo"])


class TestChordSanitization(unittest.TestCase):
    def test_sanitize_chords(self):
        self.assertEqual(sanitize_chord_for_chordpro("(C)"), "C")
        self.assertEqual(sanitize_chord_for_chordpro("D°"), "Ddim")
        self.assertEqual(sanitize_chord_for_chordpro("G4"), "Gsus4")
        self.assertEqual(sanitize_chord_for_chordpro("F#m"), "F#m")
        self.assertEqual(sanitize_chord_for_chordpro("D/F#"), "D/F#")


class TestRealPdfExtraction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lyrics = json.loads(LYRICS_PATH.read_text(encoding="utf-8"))

    def _extract(self, lci: int, start_page: int, end_page: int, title: str):
        xml_map = load_pdf_xml_cache(PDF_PATH, first_page=start_page, last_page=end_page)
        xml_pages = [(p, xml_map[p]) for p in range(start_page, end_page + 1)]
        return extract_hymn_from_xml_pages(
            xml_pages=xml_pages,
            hymn_id=str(lci),
            lci_num=lci,
            version=None,
            title=title,
            subtitle="",
            canonical_lyrics=self.lyrics[str(lci)]["lyrics"],
        )

    def test_lci_6_all_six_stanzas_and_clean_linebreaks(self):
        res = self._extract(6, 8, 8, "Aqui você tem lugar")
        self.assertTrue(res.confidence.all_stanzas_chorded)
        self.assertEqual(res.confidence.stanzas_total, 6)
        self.assertEqual(res.confidence.stanzas_pdf, 3)
        self.assertEqual(res.confidence.stanzas_projected, 3)
        self.assertEqual(res.key, "G")
        # Must NOT split "Na casa de Deus" across lines
        self.assertIn("Na casa de Deus é as[C]sim", res.chordpro)
        # Stanzas 4, 5, 6 must have chords projected
        self.assertIn("4.", res.chordpro)
        self.assertIn("5.", res.chordpro)
        self.assertIn("6.", res.chordpro)

    def test_lci_152_keeps_all_chorus_chords_and_enclitic_hyphens(self):
        res = self._extract(152, 185, 185, "Pela palavra de Deus")
        self.assertTrue(res.confidence.all_stanzas_chorded)
        self.assertIn("{start_of_chorus}", res.chordpro)
        self.assertIn("{end_of_chorus}", res.chordpro)
        # Must NOT drop D, F#m, G, D, A7 in chorus line 1
        chorus_sec = next(s for s in res.sections if s.kind == "chorus")
        chords_line1 = [ch for _, ch in chorus_sec.chords_per_line[0]]
        self.assertEqual(chords_line1, ["D", "F#m", "G", "D", "A7"])
        # Must preserve enclitic hyphens from lci-hinos.json
        plain = re.sub(r"\[[^\]]+\]", "", res.chordpro)
        self.assertIn("seguir-te", plain)
        self.assertIn("parti-lo", plain)

    def test_lci_472_fixes_pdf_typo(self):
        res = self._extract(472, 561, 561, "Graças, Senhor, eu rendo")
        self.assertTrue(res.confidence.all_stanzas_chorded)
        self.assertEqual(res.confidence.stanzas_total, 5)
        plain = re.sub(r"\[[^\]]+\]", "", res.chordpro)
        self.assertNotIn("tragalho", plain)


if __name__ == "__main__":
    unittest.main()
