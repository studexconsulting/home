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
            "1 year, 2 years (part-time)": [1], "1,5 year, 3-5 years (online programme)": [1.5], "3 jaar, 6 jaar (deeltijd)": [3],
            "24 months (120 EC)": [2], "18 maanden (60 EC)": [1.5], "This is a three-year, full-time programme.": [3],
            "This 3-year programme blends software engineering with essential skills": [3],
            "takes three years and is divided into six semesters": [3],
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
            "English, Multilingual": ["en", "multi"], "Nederlands, Meertalig": ["nl", "multi"], "Nederlands , Engels": ["nl", "en"],
        }
        for text, langs in cases.items():
            self.assertEqual(fs.languages(text), langs, text)

    def test_cities(self):
        self.assertEqual(fs.cities("Leiden/The Hague"), ["leiden", "denhaag"])
        self.assertEqual(fs.cities("Den Haag en Leiden"), ["leiden", "denhaag"])
        self.assertEqual(fs.cities("LEIDEN"), ["leiden"])
        self.assertEqual(fs.cities("Leiden, Delft, en Rotterdam"), ["leiden", "delft", "rotterdam"])
        self.assertEqual(fs.cities("100% online"), ["online"])
        self.assertEqual(fs.cities("Why study this programme in Leeuwarden?"), ["leeuwarden"])
        for place, key in {"Utrecht": "utrecht", "Middelburg": "middelburg", "Groningen": "groningen", "Maastricht": "maastricht",
                           "Venlo": "venlo", "Heerlen": "heerlen", "Sittard-Geleen": "sittard"}.items():
            self.assertEqual(fs.cities(place), [key])

    def test_degrees(self):
        cases = {
            "BSc (Bachelor of Science)": "BSc", "BA (Bachelor of Arts) / BSc (Bachelor of Science)": "BA/BSc",
            "LLB (Bachelor of Laws)": "LLB", "Psychology (MSc)": "MSc", "MSc Biomedical Sciences": "MSc", "Master of Arts": "MA",
            "MA of MSc (afhankelijk van schoolvak)": "MA/MSc", "Arts & Culture (research)": "", "Master in Health Sciences": "",
            "BA/BSc in Liberal Arts and Sciences": "BA/BSc", "MSc in Finance, MSc in Finance": "MSc", "LLM in Fiscaal Recht": "LLM",
            "in Philosophy, Politics and Economics": "",
            "You'll obtain a Bachelor of Laws (LLB) degree. This is a three-year, full-time programme.": "LLB",
            "your internationally recognised Bachelor of Arts or Bachelor of Science degree": "BA/BSc", "": "",
        }
        for text, degree in cases.items():
            self.assertEqual(fs.degrees(text), degree, text)

    def test_groningen_name(self):
        cases = {
            ("Applied Physics", "Bachelor"): "Applied Physics",
            ("Psychology (EN)", "Bachelor"): "Psychology",
            ("Psychologie (NL)", "Bachelor"): "Psychologie",
            ("Finance", "Dual Degree master"): "Finance (dual degree)",
            ("Sustainability and Environmental Psychology", "Double Degree master"): "Sustainability and Environmental Psychology (double degree)",
            ("MSc Marketing - Marketing Management", "Master"): "Marketing - Marketing Management",
            ("Master Legal Research", "Research master"): "Legal Research",
            ("Research Master in Economics and Business", "Research master"): "Research Master in Economics and Business",
            ("International Relations (60 EC)", "Master"): "International Relations",
            ("International Relations (120 EC): International Humanitarian Action", "Master"): "International Relations: International Humanitarian Action",
            ("European Studies: Euroculture (EM)", "Master"): "European Studies: Euroculture (Erasmus Mundus)",
            ("Journalism (Dutch taught)", "Master"): "Journalism (Dutch taught)",
            # slips in the title of the page; the university's own list has them right
            ("Psychological: Clinical Forensic Psychology & Victimology", "Master"): "Psychology: Clinical Forensic Psychology & Victimology",
            ("Pedagogische Wetenschappen: Jeugd: Beleid & Maatschappij", "Master"): "Pedagogische Wetenschappen: Jeugd, Beleid & Maatschappij",
        }
        for (title, kind), name in cases.items():
            self.assertEqual(fs.groningen_name(title, kind), name, title)

    def test_other_name(self):
        """The name in the other language, only if it adds something."""
        cases = {
            ("Applied Physics", "Applied Physics", "Technische Natuurkunde"): "Technische Natuurkunde",
            ("Tandheelkunde", "Dentistry", "Tandheelkunde"): "Dentistry",
            ("Rechtsgeleerdheid: Notarieel Recht", "Notarial Law", "Notarieel Recht"): "Notarial Law",
            ("Nederlands Recht: Strafrecht", "Strafrecht", "Strafrecht"): "",
            ("Data Science & Society", "Data Science and Society", "Data Science and Society"): "",
            ("Finance (dual degree)", "DDM Finance", "DDM Finance"): "",
            ("Classical, Medieval and Early Modern Studies", "Classical Medieval and Early Modern Studies", "Classical, Medieval and Early Modern Studies"): "",
            ("Life Science and Technology", "Life Science and Technology", "Life science and Technology"): "",
            ("Taalwetenschap", "", "Taalwetenschap"): "",
            ("Language and Cognition", "Language and Cognition Research", "Language and Cognition"): "",
            ("Tax Law: Customs and International Supply Chain Taxation", "", "Tax Law: Customs and International Taxation"): "",
            ("Arts and Culture: Arts and Heritage", "Arts and Culture: Arts and Heritage", "Arts and Culture: Kunst en Erfgoed"): "Arts and Culture: Kunst en Erfgoed",
            ("Communication & Information Studies", "Communication and Information Sciences", "Communication and Information Sciences"): "",
            ("Educatie - Griekse en Latijnse Taal en Cultuur", "Classics (Greek and Latin)", "Grieks en Latijn"): "Classics (Greek and Latin)",
            ("Pedagogische Wetenschappen: Jeugd, Beleid & Maatschappij", "Jeugd, Beleid & Maatschappij", "Jeugd, Beleid & Maatschappij - voltijd"): "",
            ("Urban Planning, Environment and Infrastructure (dual degree)", "DDM Urban Planning, Environment and Infrastructure",
             "DDM Urban Planning, Environmental and Infrastructure"): "",
        }
        for (name, english, dutch), other in cases.items():
            self.assertEqual(fs.other_name(name, english, dutch), other, name)

    def test_maastricht_name(self):
        cases = {
            "Psychology | Legal Psychology": ("Psychology: Legal Psychology", "", ""),
            "European Studies (Research)": ("European Studies", "", "research"),
            "Advanced Master in Privacy, Cybersecurity and Data Management (LLM)": ("Privacy, Cybersecurity and Data Management", "LLM", "advanced"),
            "Advanced Master Intellectual Property Law and Knowledge Management (MSc)": ("Intellectual Property Law and Knowledge Management", "MSc", "advanced"),
            "Physician - Clinical Researcher": ("Physician - Clinical Researcher", "", ""),
        }
        for title, expected in cases.items():
            self.assertEqual(fs.maastricht_name(title), expected, title)

    def test_maastricht_degree(self):
        """Only the study's own degree, not one of the studies that can follow it."""
        cases = {
            ("You'll obtain a Bachelor of Arts (BA) degree This is a three-year, full-time programme", "Digital Society", "bachelor"): "BA",
            ("Type of degree: Master of Science (MSc)", "Economics", "master"): "MSc",
            ("earned your internationally recognised Bachelor of Arts or Bachelor of Science degree, you", "University College Maastricht", "bachelor"): "BA/BSc",
            ("As a BSc in Sustainable Bioscience you will be highly valued", "Sustainable Bioscience", "bachelor"): "BSc",
            ("The MSc in Responsible Data Science is about more than just technical skills.", "Responsible Data Science", "master"): "MSc",
            ("alumnus of CS, now MSc student in Cybersecurity", "Computer Science", "bachelor"): "",
            ("Artificial Intelligence (MSc) : a 2-year master's programme, taught in English.", "Data Science and Artificial Intelligence", "bachelor"): "",
        }
        for (text, name, level), degree in cases.items():
            self.assertEqual(fs.maastricht_degree(text, name, level), degree, text)

    def test_fields(self):
        cases = {
            # parts of other words, and words that mean something else here
            "University College Utrecht": ["interdisciplinary"],
            "Rechtsgeleerdheid: Utrecht Law College": ["law"],
            "Nederlands Recht: Strafrecht": ["law"], "Rechtsgeleerdheid: Nederlands Recht / Dutch Law": ["law"],
            "Nederlandse taal en cultuur": ["languages"], "Dutch Studies": ["languages"],
            "Journalism (Dutch taught)": ["society"], "Journalism (English taught)": ["society"],
            "Geschiedenis: educatie en communicatie": ["history", "education"], "Communicatie en organisatie": ["society"],
            "Communication and Information Studies / Communicatie- en Informatiewetenschappen": ["society"],
            "Communication & Information Studies": ["society"],
            "Sustainable Water Management (dual degree)": ["science"], "Sustainable Marine and Coastal Management": ["science"],
            # the subjects of a university that teaches more than one
            "Informatiekunde": ["computing"], "Kunstmatige intelligentie": ["computing"], "Business Informatics": ["economics", "computing"],
            "Aardwetenschappen": ["science"], "Natuurwetenschap en innovatiemanagement": ["economics", "science"],
            "Marine Sciences": ["science"], "Nanoscience": ["science"], "Nanomaterials Science": ["science"], "Energy Science": ["science"],
            "Mechanical Engineering": ["science"], "Circular Engineering": ["science"], "Water Technology (joint degree)": ["science"],
            "Crop Biotechnology and Engineering": ["science"], "Biobased Materials": ["science"], "Security and Network Engineering": ["computing"],
            "Bioinformatics and Biocomplexity": ["computing", "science"],
            "Epidemiology": ["health"], "Fysiotherapiewetenschap": ["health"], "Verplegingswetenschap": ["health"],
            "Bewegingswetenschappen / Human Movement Sciences": ["health"], "Regenerative Medicine and Technology": ["science", "health"],
            "Spatial Planning": ["society"], "Designing Spatial Transformations": ["society"],
            "Film and Television Cultures": ["society", "arts"],
            "Migration, Ethnic Relations and Multiculturalism": ["politics", "society"],
            "Applied Ethics": ["history"], "Classical, Medieval and Early Modern Studies": ["history"],
            "Controlling profile": ["economics"], "International Executive Master of Auditing": ["economics"],
            "European Public Affairs": ["politics"], "International Laws": ["law"],
            "Leraar Voorbereidend Hoger Onderwijs in de Bètawetenschappen": ["science", "education"],
        }
        for name, chosen in cases.items():
            self.assertEqual(fs.fields(name, "https://x.nl/a-study"), chosen, name)

    def test_fields_chosen_by_hand(self):
        """The end of the url counts, whatever follows the path."""
        name = "A name that says nothing"
        self.assertEqual(fs.fields(name, "https://x.nl/master/societal-transitions"), ["society", "politics"])
        self.assertEqual(fs.fields(name, "https://x.nl/master/societal-transitions/?lang=en"), ["society", "politics"])

    def test_split_title(self):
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
            self.assertEqual(fs.split_title(text), expected, text)


class Data(unittest.TestCase):
    """The published lists are complete and usable."""

    @classmethod
    def setUpClass(cls):
        cls.lists = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "data/studies").glob("*.json"))}

    def test_every_university(self):
        self.assertEqual(set(self.lists), set(fs.UNIVERSITIES))
        # About 95 % of December 2026. A much shorter list means a university changed its pages.
        for key, least in {"leiden": 315, "uva": 320, "erasmus": 150, "utrecht": 185, "groningen": 265, "maastricht": 123}.items():
            self.assertGreaterEqual(len(self.lists[key]["studies"]), least, key)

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
                self.assertTrue(set(s["languages"]) <= set(fs.LANGUAGES), where)
                self.assertTrue(set(s["cities"]) <= set(fs.CITIES), where)
                self.assertTrue(all(0.5 <= y <= 6 for y in s["years"]), where)
                self.assertFalse(s.get("fixus") and s["level"] == "master", where)
                self.assertFalse(s.get("kind") and s["level"] == "bachelor", where)

    def test_every_limited_study_was_found(self):
        for key, listed in fs.FIXUS.items():
            names = {s["name"] for s in self.lists[key]["studies"] if s.get("fixus")}
            self.assertEqual(len(names), len(listed), f"{key}: {names}")

    def test_known_studies(self):
        """Facts read by hand on the official pages in December 2026."""
        cases = {
            "utrecht": {
                "Economics and Business Economics": {"alt": "Economie en bedrijfseconomie", "languages": ["nl", "en"], "english": True, "degree": "BSc", "years": [3], "cities": ["utrecht"]},
                "Economics and Mathematics": {"languages": ["nl", "en"], "english": None},          # both languages are needed
                "Linguistics": {"alt": "Taalwetenschap", "english": True, "level": "bachelor"},     # it has specialisations in English
                "University College Roosevelt": {"cities": ["middelburg"], "degree": "BA/BSc", "languages": ["en"]},
                "Geneeskunde": {"languages": ["nl"], "english": None, "fixus": True},
                "Modern and Contemporary History": {"kind": "research", "years": [2]},
                "Epidemiology Postgraduate": {"kind": "advanced", "years": [1.5]},
            },
            "groningen": {
                "Applied Physics": {"alt": "Technische Natuurkunde", "url": "https://www.rug.nl/bachelors/applied-physics/?lang=en", "degree": "BSc", "years": [3], "english": True},
                "Psychology": {"alt": "Psychologie", "fixus": True, "english": True, "languages": ["en"], "fields": ["psychology"]},
                "Psychologie": {"fixus": True, "english": None, "languages": ["nl", "en"]},
                "Medicine": {"alt": "Geneeskunde", "languages": ["nl"], "fixus": True},
                "Sustainable Futures": {"cities": ["leeuwarden"], "years": [1]},
                "Finance (dual degree)": {"degree": "MSc", "years": [1.5]},
                "Psychology: Theory and History of Psychology": {"degree": "MSc", "years": [1]},    # the list links it without a final slash
                "Fiscaal Recht": {"degree": "LLM", "languages": ["nl"], "url": "https://www.rug.nl/masters/tax-law/"},
                "Econometrics, Operations Research and Actuarial Studies": {"kind": None, "years": [1]},    # research, but not a research master's
                "Interdisciplinary Research in Health Dynamics": {"kind": "research"},
                "Islands and Sustainability (Erasmus Mundus)": {"kind": "research"},
            },
            "maastricht": {
                "Medicine": {"alt": "Geneeskunde", "languages": ["nl"], "degree": "BSc", "years": [3], "fixus": True},
                "Psychology": {"alt": "Psychologie", "languages": ["nl", "en"], "english": True, "fixus": True},
                "Computer Science": {"years": [3], "english": True, "cities": ["maastricht"]},
                "University College Maastricht": {"degree": "BA/BSc", "years": [3]},
                "Biobased Materials": {"cities": ["sittard"], "degree": "MSc", "years": [2]},
                "Cognitive and Clinical Neuroscience: Neuropsychology": {"kind": "research", "years": [2]},
                "Full-time MBA": {"kind": "advanced", "years": [1], "languages": ["en"]},
                "European Studies": {"kind": "research", "alt": None},
                "Physician - Clinical Researcher": {"alt": "Arts-Klinisch Onderzoeker", "fields": ["health", "science"]},   # arts: doctor
            },
        }
        for key, studies in cases.items():
            for name, facts in studies.items():
                found = [s for s in self.lists.get(key, {"studies": []})["studies"] if s["name"] == name]
                self.assertTrue(any(all(s.get(k) == v for k, v in facts.items()) for s in found), f"{key}: {name}: {found}")


if __name__ == "__main__":
    unittest.main()
