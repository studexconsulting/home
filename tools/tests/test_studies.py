"""python3 -m unittest discover tools/tests"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import fetch_studies as fs  # noqa: E402


class Parsing(unittest.TestCase):
    def test_years(self):
        cases = {
            "2 years": [2], "One year": [1], "1 YEAR": [1], "1 jaar (deeltijd 2 jaar)": [1], "1 or 2 years": [1, 2],
            "1 year (ft), 2 years (pt or Blended Learning)": [1], "1 year (full-time) or 1.5 year (part-time)": [1],
            "1 YEAR (FULL-TIME) OR 1,5 YEAR (PART-TIME)": [1], "3 years (specialisation 1 year)": [3],
            "Full programme: 3 years. The major choice is made at the end of year 1.": [3],
            "Hele studie: 3 jaar. De Major keuze vindt plaats aan het einde van jaar 1.": [3],
            "18 months": [1.5], "120 EC, 24 maanden": [2], "180 EC EC, 36 months": [3], "24 months": [2], "3 jaren": [3],
            "1,5 - 2 jaar": [1.5, 2], "": [],
        }
        for text, years in cases.items():
            self.assertEqual(fs.years(text), years, text)

    def test_languages(self):
        cases = {
            "English": ["en"], "ENGLISH": ["en"], "Nederlands": ["nl"], "Dutch and English": ["nl", "en"],
            "Nederlands/Engels": ["nl", "en"], "English (partly in Dutch)": ["en"],
            "Dutch (with some English-taught courses)": ["nl"], "German / English": ["en", "de"],
            "English. Classes for which reading knowledge of Dutch is required may be taught in Dutch.": ["en"],
            "English, Language of the study programme": ["en", "own"], "Nederlands en doeltaal": ["nl", "own"],
            "Master of Laws": [], "": [],
        }
        for text, langs in cases.items():
            self.assertEqual(fs.languages(text), langs, text)

    def test_cities(self):
        self.assertEqual(fs.cities("Leiden/The Hague"), ["leiden", "denhaag"])
        self.assertEqual(fs.cities("Den Haag en Leiden"), ["leiden", "denhaag"])
        self.assertEqual(fs.cities("LEIDEN"), ["leiden"])
        self.assertEqual(fs.cities("Leiden, Delft, en Rotterdam"), ["leiden", "delft", "rotterdam"])
        self.assertEqual(fs.cities("100% online"), ["online"])

    def test_leiden_name(self):
        cases = {
            "Archaeology (BA)": ("Archaeology", "BA", ""),
            "Air and Space Law (Advanced LL.M.)": ("Air and Space Law", "LLM", "advanced"),
            "Asian Studies (research) (MA)": ("Asian Studies", "MA", "research"),
            "Archaeology (Research MA)": ("Archaeology", "MA", "research"),
            "Chinese Studies (MA) (120EC)": ("Chinese Studies (120 EC)", "MA", ""),
            "Archaeology (MA/MSc)": ("Archaeology", "MA/MSc", ""),
            "Academic Teacher Training (BSc&BEd)": ("Academic Teacher Training", "BSc/BEd", ""),
            "Law (LL.B.)": ("Law", "LLB", ""),
            "Leerproblemen (Msc)": ("Leerproblemen", "MSc", ""),
            "Clinical Psychology (English-taught) (MSc)": ("Clinical Psychology (English-taught)", "MSc", ""),
            "Digital Media and Society": ("Digital Media and Society", "", ""),
        }
        for text, expected in cases.items():
            self.assertEqual(fs.leiden_name(text), expected, text)


class Data(unittest.TestCase):
    """The published lists are complete and usable."""

    @classmethod
    def setUpClass(cls):
        cls.lists = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "data/studies").glob("*.json"))}

    def test_three_universities(self):
        self.assertEqual(set(self.lists), {"leiden", "uva", "erasmus"})
        # December 2026: 160, 341 and 332. A much shorter list means a university changed its pages.
        self.assertGreaterEqual(len(self.lists["erasmus"]["studies"]), 150)
        self.assertGreaterEqual(len(self.lists["uva"]["studies"]), 320)
        self.assertGreaterEqual(len(self.lists["leiden"]["studies"]), 315)

    def test_every_study_is_usable(self):
        for key, data in self.lists.items():
            urls = [s["url"] for s in data["studies"]]
            self.assertEqual(len(urls), len(set(urls)), f"{key}: repeated url")
            for s in data["studies"]:
                where = f"{key}: {s['name']}"
                self.assertIn(s["level"], ("bachelor", "master"), where)
                self.assertTrue(s["url"].startswith("https://"), where)
                self.assertTrue(s["fields"], where)
                self.assertTrue(set(s["fields"]) <= set(fs.FIELDS), where)
                self.assertTrue(set(s["languages"]) <= {"nl", "en", "own", "de", "fr", "it", "es", "pt", "ja"}, where)
                self.assertTrue(all(0.5 <= y <= 6 for y in s["years"]), where)
                self.assertFalse(s.get("fixus") and s["level"] == "master", where)

    def test_every_limited_study_was_found(self):
        for key, listed in fs.FIXUS.items():
            names = {s["name"] for s in self.lists[key]["studies"] if s.get("fixus")}
            self.assertEqual(len(names), len(listed), f"{key}: {names}")


if __name__ == "__main__":
    unittest.main()
