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
    python3 tools/build_studies.py       # writes the lists into the three pages
    python3 tools/build_llm.py
    python3 -m unittest discover tools/tests

The bachelor's with limited places (`FIXUS` in `tools/fetch_studies.py`) are checked by hand once a year. To add a university, write its function in `fetch_studies.py`, add its name in `build_studies.py`, put its filter button and its name in the texts of the three pages, and link to its studies from its card on the universities pages. The tests check the button and the link.

The search words that mean the same in Spanish, Catalan, English and Dutch are in `assets/js/studies.js`.

## Free PDF guides

`guias-gratis.html` asks for an email (Formspree) and then shows the links to the PDFs in `assets/guias`. The field `contacto_servicios` only arrives when the visitor ticked the box: write about the services only to those people. Check the figures in the PDFs every January and October.

## Fonts and photos

They are served from `assets/fonts` and `assets/img/photos`, so visitors' browsers contact no third party. The cookie policy says so: do not load fonts, images, analytics or embeds from another host without updating `cookies.html`, `privacidad.html` and their translations.
