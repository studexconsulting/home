"""python3 -m unittest discover tools/tests"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import build_studies as bs  # noqa: E402
import fetch_studies as fs  # noqa: E402

PSYCHOLOGY = {"name": "Psychology", "url": "https://x.nl/p", "level": "bachelor", "degree": "BSc", "languages": ["nl", "en"],
              "english": True, "cities": ["leiden"], "years": [3], "alt": "Psychologie", "fields": ["psychology"], "fixus": True}


class Row(unittest.TestCase):
    def test_every_language(self):
        expected = {
            "es": ("Bachelor (BSc) · Universiteit Leiden · Leiden · 3 años · Neerlandés o inglés",
                   "Plazas limitadas: solicitud hasta el 15 de enero", "Quiero estudiar esto", 'href="/#formulario"'),
            "ca": ("Bachelor (BSc) · Universiteit Leiden · Leiden · 3 anys · Neerlandès o anglès",
                   "Places limitades: sol·licitud fins al 15 de gener", "Vull estudiar això", 'href="ca.html#formulari"'),
            "en": ("Bachelor's (BSc) · Universiteit Leiden · Leiden · 3 years · Dutch or English",
                   "Limited places: apply by 15 January", "I want to study this", 'href="en.html#form"'),
        }
        for lang, texts in expected.items():
            row = bs.row(PSYCHOLOGY, "leiden", lang)
            for text in texts:
                self.assertIn(text, row)
            self.assertIn('data-s="bachelor leiden en nl psychology"', row)

    def test_unknown_facts_are_left_out(self):
        row = bs.row({**PSYCHOLOGY, "degree": "", "languages": [], "english": False, "cities": [], "years": [], "fixus": False}, "leiden", "es")
        self.assertIn(">Bachelor · Universiteit Leiden</p>", row)
        self.assertNotIn("Plazas", row)
        self.assertIn('data-s="bachelor leiden psychology"', row)

    def test_only_the_english_track_is_limited(self):
        self.assertIn("Limited places in the English track", bs.row({**PSYCHOLOGY, "fixus": "en"}, "uva", "en"))

    def test_words(self):
        self.assertEqual(bs.length([1], "es"), "1 año")
        self.assertEqual(bs.length([1, 2], "es"), "1 o 2 años")
        self.assertEqual(bs.length([1.5], "ca"), "1,5 anys")
        self.assertEqual(bs.length([1.5, 2], "en"), "1.5 or 2 years")
        self.assertEqual(bs.spoken({"languages": ["nl", "en"], "english": False}, "es"), "Neerlandés e inglés")
        self.assertEqual(bs.spoken({"languages": ["en", "fr"], "english": True}, "es"), "Inglés y francés")
        self.assertEqual(bs.spoken({"languages": ["nl", "own"], "english": False}, "en"), "Dutch and the language studied")
        self.assertEqual(bs.spoken({"languages": ["nl", "en", "own"], "english": True}, "ca"), "Neerlandès o anglès")
        self.assertEqual(bs.spoken({"languages": ["nl", "multi"], "english": False}, "es"), "Neerlandés y otros idiomas")
        self.assertEqual(bs.spoken({"languages": ["en", "multi"], "english": True}, "ca"), "Anglès i altres llengües")
        self.assertEqual(bs.spoken({"languages": ["en", "multi"], "english": True}, "en"), "English and other languages")

    def test_every_fact_has_a_word(self):
        self.assertEqual(set(bs.UNIVERSITIES), set(fs.UNIVERSITIES))
        for lang, text in bs.TEXT.items():
            self.assertEqual(set(text["cities"]), set(fs.CITIES), lang)
            self.assertEqual(set(text["languages"]), set(fs.LANGUAGES), lang)
            self.assertEqual(set(text["fields"]), set(fs.FIELDS), lang)

    def test_names_are_escaped(self):
        self.assertIn("Health &amp; Care", bs.row({**PSYCHOLOGY, "name": "Health & Care"}, "leiden", "en"))


class Pages(unittest.TestCase):
    def test_every_university_has_a_button(self):
        for page in bs.PAGES.values():
            buttons = re.findall(r'data-filter-group="university">(.*?)</div>', (ROOT / page).read_text(encoding="utf-8"), re.S)
            self.assertEqual(re.findall(r'data-pick="(\w+)"', buttons[0]), list(bs.UNIVERSITIES), page)

    def test_number_of_universities(self):
        for page in bs.PAGES.values():
            self.assertIn(f"<!-- studies:universities -->{len(bs.UNIVERSITIES)}<!--", (ROOT / page).read_text(encoding="utf-8"), page)

    def test_every_university_links_to_its_studies(self):
        for page, finder in zip(("destinos.html", "ca-destinos.html", "en-destinos.html"), bs.PAGES.values()):
            links = re.findall(rf'href="{finder}#(\w+)"', (ROOT / page).read_text(encoding="utf-8"))
            self.assertEqual(sorted(links), sorted(bs.UNIVERSITIES), page)

    def test_pages_match_the_lists(self):
        for page, text in bs.render().items():
            self.assertEqual(page.read_text(encoding="utf-8"), text, f"{page.name}: run python3 tools/build_studies.py")

    def test_every_study_is_on_every_page(self):
        total = sum(len(data["studies"]) for data in bs.lists().values())
        for page in bs.PAGES.values():
            self.assertEqual(len(re.findall("<li data-s=", (ROOT / page).read_text(encoding="utf-8"))), total, page)


if __name__ == "__main__":
    unittest.main()
