import sys
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_llm

QUIZ = """<html lang="en"><body><main><h1>Which bachelor's suits you?</h1>
<section id="quiz"><h2>Take the quiz</h2><form><p>Question 1</p></form><div hidden><p>Your result</p></div></section>
<section><h2>All the subjects</h2><div class="faq-list">
<details><summary><span>Law <small>2 bachelor's, 1 in English</small></span></summary><div class="faq-answer"><p>How laws are made.</p><ul class="study-list"><li><a href="https://x.nl/law">Law</a></li></ul></div></details>
<details><summary><span>Arts <small>1 bachelor's, none in English</small></span></summary><div class="faq-answer"><p>Music and film.</p><ul class="study-list"><li><a href="https://x.nl/arts">Arts</a></li></ul></div></details>
</div></section></main></body></html>"""


class Quiz(unittest.TestCase):
    def body(self, whole):
        page = {"soup": BeautifulSoup(QUIZ, "html.parser"), "path": Path("en-quiz.html"), "url": "https://studexconsulting.eu/en-quiz.html"}
        return build_llm.body(page, whole)

    def test_its_own_copy_has_every_study(self):
        text = self.body(whole=True)
        for part in ("### Law · 2 bachelor's, 1 in English", "How laws are made.", "(https://x.nl/law)", "(https://x.nl/arts)",
                     "[Take the quiz](https://studexconsulting.eu/en-quiz.html#quiz)"):
            self.assertIn(part, text)
        for part in ("Question 1", "Your result"):
            self.assertNotIn(part, text)

    def test_the_file_with_every_page_only_links_to_the_studies(self):
        text = self.body(whole=False)
        self.assertNotIn("https://x.nl/", text)
        self.assertEqual(text.count("https://studexconsulting.eu/en-quiz.md"), 1)
        self.assertLess(text.index("en-quiz.md"), text.index("### Law"))
        self.assertIn("Music and film.", text)


if __name__ == "__main__":
    unittest.main()
