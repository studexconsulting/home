"""python3 -m unittest discover tools/tests"""
import json
import random
import re
import shutil
import subprocess
import sys
import unittest
from itertools import chain
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import build_studies as bs  # noqa: E402

QUIZ = json.loads((ROOT / "data/quiz.json").read_text(encoding="utf-8"))
AREAS = QUIZ["areas"]
QUESTIONS = {q["id"]: q for q in QUIZ["questions"]}
BACHELORS = [s for data in bs.lists().values() for s in data["studies"] if s["level"] == "bachelor"]
LANGS = ("es", "ca", "en")


class Data(unittest.TestCase):
    def test_every_bachelor_has_an_area(self):
        offered = {s["name"].lower() for s in BACHELORS}
        placed = {name.lower() for name in chain(QUIZ["left out"], *(a["studies"] for a in AREAS.values()))}
        self.assertEqual(sorted(offered - placed), [], "new: add them to an area in data/quiz.json")
        self.assertEqual(sorted(placed - offered), [], "not offered any more: take them out of data/quiz.json")

    def test_no_study_is_twice_in_an_area(self):
        for key, area in AREAS.items():
            names = [name.lower() for name in area["studies"]]
            self.assertEqual(len(names), len(set(names)), key)

    def test_everything_is_in_three_languages(self):
        for question in QUIZ["questions"]:
            for text in (question, *question["options"]):
                for lang in LANGS:
                    self.assertTrue(text[lang].strip(), text)
        for key, area in AREAS.items():
            for lang in LANGS:
                name, description = area[lang]
                self.assertTrue(name and description.endswith("."), f"{key} {lang}")

    def test_points_go_to_areas_that_exist(self):
        for question in QUIZ["questions"]:
            for option in question["options"]:
                self.assertLessEqual(set(option.get("points", {})), set(AREAS), option["en"])

    def test_every_area_is_taught_in_dutch(self):
        """The results say that an area without studies in English is only taught in Dutch"""
        dutch = {s["name"].lower() for s in BACHELORS if "nl" in s["languages"]}
        for key, area in AREAS.items():
            self.assertTrue(dutch & {name.lower() for name in area["studies"]}, key)


def answers(**chosen):
    """The answers with these English texts, e.g. school=["Maths"]"""
    out = []
    for question, texts in chosen.items():
        options = {o["en"]: o for o in QUESTIONS[question]["options"]}
        out += [{"text": text, "points": options[text].get("points", {})} for text in texts]
    return out


def rank(*cases):
    script = "const cases = JSON.parse(require('fs').readFileSync(0, 'utf8')); console.log(JSON.stringify(cases.map(require(process.argv[1]))))"
    run = subprocess.run(["node", "-e", script, str(ROOT / "assets/js/quiz.js")], input=json.dumps(cases), capture_output=True, text=True)
    if run.returncode:
        raise AssertionError(run.stderr)
    return json.loads(run.stdout)


@unittest.skipUnless(shutil.which("node"), "needs node")
class Match(unittest.TestCase):
    def top(self, **chosen):
        return [area["key"] for area in rank(answers(**chosen))[0][:3]]

    def test_points_add_up(self):
        a, b, c = ({"text": t, "points": p} for t, p in (("A", {"law": 1, "arts": 3}), ("B", {"law": 3}), ("C", {"arts": -2, "maths": -1})))
        self.assertEqual(rank([a, b, c])[0], [{"key": "law", "score": 4, "why": ["B", "A"]}, {"key": "arts", "score": 1, "why": ["A"]}])

    def test_the_reasons_are_the_three_answers_that_count_most(self):
        case = [{"text": t, "points": {"law": n}} for t, n in (("one", 1), ("three", 3), ("two", 2), ("also one", 1))]
        self.assertEqual(rank(case)[0][0]["why"], ["three", "two", "one"])

    def test_a_tie_goes_to_the_area_with_the_strongest_reason(self):
        case = [{"text": "A", "points": {"law": 1, "arts": 1}}, {"text": "B", "points": {"law": 2}}, {"text": "C", "points": {"law": 1, "arts": 3}}]
        self.assertEqual([(area["key"], area["score"]) for area in rank(case)[0]], [("arts", 4), ("law", 4)])

    def test_people(self):
        people = {
            "a future doctor": (dict(school=["Biology", "Chemistry"], curious=["How the body works"], doing=["Doing experiments", "Listening and helping"],
                                     future=["Looking after people's health"], maths=["I can manage maths"]), {"medicine", "biomedical", "pharmacy"}),
            "a programmer": (dict(school=["Maths", "Technology and computing"], curious=["Robots, apps and AI"], doing=["Programming and building things"],
                                  future=["Inventing technology"], maths=["I enjoy maths"]), {"computing", "ai", "engineering"}),
            "a founder": (dict(school=["Economics and business"], curious=["Money and companies"], doing=["Organising people and plans"],
                               future=["Starting or running a company"], maths=["I can manage maths"]), {"business", "economics", "government"}),
            "a scientist": (dict(school=["Physics", "Maths"], curious=["Atoms, energy and stars"], doing=["Solving problems with numbers"],
                                 future=["Discovering something new"], maths=["I enjoy maths"]), {"physics", "maths", "chemistry"}),
            "a traveller": (dict(school=["Languages"], curious=["Other languages and cultures"], doing=["Reading and writing"],
                                 future=["Working in other countries"], maths=["The less maths, the better"]), {"languages", "regions", "linguistics"}),
            "an artist": (dict(school=["Art, music or drama"], curious=["Films, books and art"], doing=["Creating and designing"],
                               future=["Telling stories"], maths=["The less maths, the better"]), {"arts", "communication", "literature"}),
        }
        for who, (chosen, expected) in people.items():
            self.assertEqual(set(self.top(**chosen)), expected, who)

    def test_first_choice(self):
        people = {
            "law": dict(school=["History", "Philosophy"], curious=["Crime and justice", "Politics and conflicts"], doing=["Debating and convincing"],
                        future=["Defending people's rights"]),
            "psychology": dict(school=["Biology", "Philosophy"], curious=["How people think"], doing=["Listening and helping"], future=["Looking after people's health"]),
            "planet": dict(school=["Geography", "Biology"], curious=["Nature and the climate"], doing=["Getting out and exploring"], future=["Protecting the planet"]),
            "politics": dict(school=["History"], curious=["Politics and conflicts"], doing=["Debating and convincing"], future=["Working in other countries"]),
            "education": dict(school=["Languages"], curious=["How children learn"], doing=["Listening and helping"], future=["Teaching"]),
            "history": dict(school=["History"], curious=["How people lived centuries ago"], doing=["Reading and writing"], future=["Teaching"]),
        }
        for area, chosen in people.items():
            self.assertEqual(self.top(**chosen)[0], area)

    def test_every_area_can_come_first(self):
        for area in AREAS:
            best = []
            for question in QUIZ["questions"]:
                options = sorted(question["options"], key=lambda o: -o.get("points", {}).get(area, 0))[:question["max"]]
                best += [{"text": o["en"], "points": o.get("points", {})} for o in options if o.get("points", {}).get(area, 0) > 0]
            self.assertEqual(rank(best)[0][0]["key"], area)

    def test_random_answers(self):
        """Nobody who avoids maths gets the subjects that are all maths, and whoever wants several subjects gets the broad degrees"""
        dice = random.Random(7)
        free = [q for q in QUIZ["questions"] if q["id"] in ("school", "curious", "doing", "future")]
        cases = []
        for _ in range(3000):
            picked = [o for q in free for o in dice.sample(q["options"], dice.randint(1, q["max"]))]
            fixed = answers(maths=["The less maths, the better"], breadth=["Several subjects, choosing as I go"])
            cases.append([{"text": o["en"], "points": o["points"]} for o in picked] + fixed)
        for areas in rank(*cases):
            top = [area["key"] for area in areas[:3]]
            self.assertEqual(len(top), 3)
            self.assertIn("broad", top)
            self.assertFalse({"maths", "econometrics", "physics"} & set(top), top)


class Pages(unittest.TestCase):
    def pages(self):
        for lang, page in bs.QUIZ_PAGES.items():
            yield lang, page, (ROOT / page).read_text(encoding="utf-8")

    def test_questions(self):
        question = {"id": "maths", "max": 1, "en": "Maths & you?", "options": [{"en": "I like it", "points": {"maths": 2, "ai": 1}}, {"en": "In English", "only": "en"}]}
        html = bs.question(question, 5, 7, "en")
        for part in ("Question 5 of 7", "Maths &amp; you?", "Choose one.", 'type="radio"', 'data-points="maths:2 ai:1"', 'data-only="en"', 'data-max="1"', " hidden>"):
            self.assertIn(part, html)
        first = bs.question({**question, "max": 3}, 1, 7, "en")
        self.assertIn('type="checkbox"', first)
        self.assertIn("Choose up to three.", first)
        self.assertNotIn(" hidden>", first)

    def test_every_input_has_its_own_label(self):
        # The app that writes the emails finds each answer in data/quiz.json by these ids
        ids = [f"{q['id']}-{n}" for q in QUIZ["questions"] for n, _ in enumerate(q["options"], 1)]
        for _, page, text in self.pages():
            inputs = re.findall(r'<input class="visually-hidden" type="\w+" id="([\w-]+)"', text)
            self.assertEqual(inputs, ids, page)
            self.assertEqual(len(set(inputs)), len(inputs), page)
            self.assertEqual(inputs, re.findall(r'<label class="chip" for="([\w-]+)"', text), page)

    def test_area(self):
        studies = [({"name": n, "url": f"https://x.nl/{n}", "level": "bachelor", "languages": [lang], "english": lang == "en", "cities": [], "years": [], "fields": []}, "uva")
                   for n, lang in (("Rechten", "nl"), ("Law B", "en"), ("Law A", "en"), ("Other", "en"))]
        area = {"es": ["Derecho", "Leyes."], "studies": ["Law A", "law b", "Rechten"]}
        html = bs.area("law", area, studies, "es")
        self.assertIn('<details data-area="law"><summary><span>Derecho <small>3 bachelors, 2 en inglés</small></span></summary>', html)
        self.assertEqual(re.findall(r'href="https://x.nl/([^"]+)"', html), ["Law A", "Law B", "Rechten"])     # English first, then as listed in the area
        self.assertIn("<small>1 bachelor, ninguno en inglés</small>", bs.area("law", {**area, "studies": ["Rechten"]}, studies, "es"))

    def test_every_area_and_every_bachelor_is_on_every_page(self):
        left_out = {name.lower() for name in QUIZ["left out"]}
        links = {s["url"] for s in BACHELORS if s["name"].lower() not in left_out}
        for lang, page, text in self.pages():
            self.assertEqual(set(re.findall(r'<li data-s="bachelor [^"]*"><div><a href="([^"]+)"', text.replace("&amp;", "&"))), links, page)
            self.assertEqual(sorted(re.findall(r'<details data-area="(\w+)">', text)), sorted(AREAS), page)
            self.assertIn(f"<!-- studies:bachelors -->{len(links)}<!--", text)
            for area in AREAS.values():
                self.assertIn(f"<summary><span>{area[lang][0]} <small>", text)

    def test_the_site_leads_to_the_quiz(self):
        home = {"es": "index.html", "ca": "ca.html", "en": "en.html"}
        for lang, page in bs.QUIZ_PAGES.items():
            for name in (home[lang], bs.PAGES[lang]):
                main = re.search(r"<main.*</main>", (ROOT / name).read_text(encoding="utf-8"), re.S)[0]
                self.assertIn(f'href="{page}"', main, name)
        for path in ROOT.glob("*.html"):
            text = path.read_text(encoding="utf-8")
            page = bs.QUIZ_PAGES[re.search(r'<html lang="(\w+)', text)[1]]
            footer = re.search(r"<footer.*</footer>", text, re.S)[0]
            self.assertRegex(footer, f'<li><a href="/?{re.escape(page)}">', path.name)
        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        for page in bs.QUIZ_PAGES.values():
            self.assertIn(f"<loc>https://studexconsulting.eu/{page}</loc>", sitemap)

    def test_the_email_is_the_last_step(self):
        privacy = {"es": "privacidad.html", "ca": "ca-privacitat.html", "en": "en-privacy.html"}
        for lang, page, text in self.pages():
            form = re.search(r"<form.*?</form>", text, re.S)[0]
            step = form[form.index('<div class="quiz-question quiz-email'):]
            self.assertNotIn("quiz-options", step, "nothing comes after the email")
            self.assertRegex(step, r'^<div[^>]* hidden>', page)
            self.assertRegex(step, r'<label for="quiz-email">[^<]+</label>\s*<input id="quiz-email" type="email" name="email" autocomplete="email"[^>]* required>')
            self.assertIn('name="_gotcha" class="hp"', step)
            self.assertIn(f'href="{privacy[lang]}"', step)
            self.assertIn("16", step, "under 16 a parent does this")
            # Without novalidate the browser would stop every question because of the empty email
            self.assertIn(" novalidate ", form[:form.index(">")])
            for name in ("data-error", "data-email-error", "data-sending", "data-failed"):
                self.assertRegex(form, f'{name}="[^"]+"', page)

    def test_results_go_to_studex(self):
        for _, page, text in self.pages():
            form = re.search(r"<form[^>]*>", text)[0]
            self.assertIn('data-send="https://studex-os.vercel.app/api/quiz"', form, page)
            self.assertIn('action="https://formspree.io/f/mnjenpbr" method="POST"', form, page)

    def test_visitors_know_about_the_email_from_the_start(self):
        """The note under every question says it, and nothing says the contrary any more"""
        notes = {"es": "Al final te pediremos el correo", "ca": "Al final et demanarem el correu", "en": "At the end we'll ask for your email"}
        for lang, page, text in self.pages():
            self.assertRegex(text, f'<p class="quiz-note">{notes[lang]}')
        old = ("sin dejar tu correo", "sense deixar el correu", "no email needed", "No te pedimos el correo", "No et demanem el correu", "We don't ask for your email",
               "no se envían a nadie", "no s'envien a ningú", "aren't sent to anyone")
        for path in chain(ROOT.glob("*.html"), ROOT.glob("*.md"), ROOT.glob("*.txt")):
            text = path.read_text(encoding="utf-8")
            for claim in old:
                self.assertNotIn(claim, text, path.name)

    def test_the_numbers_written_as_words(self):
        words = {"es": ("Siete preguntas", "seis universidades"), "ca": ("Set preguntes", "sis universitats"), "en": ("Seven questions", "six Dutch universities")}
        self.assertEqual((len(QUIZ["questions"]), len(bs.UNIVERSITIES)), (7, 6), "change the numbers in the texts of the three pages too")
        for lang, page, text in self.pages():
            for part in words[lang]:
                self.assertIn(part, text, page)


if __name__ == "__main__":
    unittest.main()
