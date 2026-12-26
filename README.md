# home

Static site for studexconsulting.eu (Spanish by default, `ca-*` Catalan, `en-*` English).

## Files for AI assistants

`llms.txt`, `llms-full.txt` and every page's `.md` copy are generated from the HTML. After changing any page, run:

    pip install beautifulsoup4 markdownify
    python3 tools/build_llm.py

`python3 tools/build_llm.py --check` tells you whether they are out of date.

`.nojekyll` must stay: without it GitHub Pages would turn each `.md` into an `.html` with the same name as the real page.

## Study finder

`buscador-estudios.html`, `ca-cercador-estudis.html` and `en-study-finder.html` list the studies in `data/studies/*.json`, which come from each university's own pages. To refresh them (a good moment is October, when the new year's studies are announced):

    pip install beautifulsoup4 lxml
    python3 tools/fetch_studies.py       # reads the universities' pages, prints what is new and what is gone
    python3 tools/build_studies.py       # writes the lists into the finder and the quiz
    python3 tools/build_llm.py
    python3 -m unittest discover tools/tests

The bachelor's with limited places (`FIXUS` in `tools/fetch_studies.py`) are checked by hand once a year. To add a university, write its function in `fetch_studies.py`, add its name in `build_studies.py`, put its filter button and its name in the texts of the three pages, and link to its studies from its card on the universities pages. The tests check the button and the link.

The search words that mean the same in Spanish, Catalan, English and Dutch are in `assets/js/studies.js`.

## Study quiz

`test-que-estudiar-holanda.html`, `ca-test-que-estudiar-holanda.html` and `en-quiz-what-to-study-netherlands.html` help a student choose a bachelor's. The questions, the areas and the points each answer gives to each area are in `data/quiz.json`. After changing it:

    python3 tools/build_studies.py
    python3 tools/build_llm.py
    python3 -m unittest tools/tests/test_quiz.py       # needs node

The tests take the quiz as several kinds of student and check that every area can come first, and they list any new bachelor's that has no area yet. The result is worked out in the visitor's browser (`assets/js/quiz.js`).

Before showing the result, the quiz asks for an email address and sends it, with the answers and the result, to the address in `data-send` (the Studex app). The app emails the result to Studex and to the student, who also gets an invitation to the free call. If the app doesn't answer within 15 seconds, everything goes to Formspree like the other forms; the student gets no automatic email then, so write to them yourself.

The app reads the words for those emails from the published `data/quiz.json`, so keep the ids of the questions, the order of the answers and the keys of the areas in step with the pages (the two commands above do that). Its emails link to one area with `…html#pharmacy`, which opens it in the list. What the quiz collects has to be on the privacy pages.

## Free PDF guides

`guias-gratis.html` sends the request to the Studex app (`data-send`), which keeps it and emails the links, and then shows the links to the PDFs in `assets/guias` on the page. If the app doesn't answer within 15 seconds, the request goes to Formspree instead and no email goes out. The field `contacto_servicios` only arrives when the visitor ticked the box: write about the services only to those people. Its value is the text next to the box, word for word, because the app keeps it as the record of what they agreed to: change both together. The app has the file names of the PDFs, so renaming one means changing it there too. Check the figures in the PDFs every January and October.

## Visits

`assets/js/site.js` adds one to the day's totals in the Studex app (`/api/visits`) for each page view, WhatsApp click, form sent and guide request. No cookies, nothing stored in the browser, no IP address or identifier kept. It only runs on studexconsulting.eu, and nothing changes for the visitor when the app is down. The totals are on the app's Website page. The privacy and cookie pages describe exactly what is counted: update them if that changes.

## Fonts and photos

They are served from `assets/fonts` and `assets/img/photos`, so visitors' browsers contact no third party to show the pages. The cookie policy says so: do not load fonts, images, other analytics or embeds from another host without updating `cookies.html`, `privacidad.html` and their translations.
