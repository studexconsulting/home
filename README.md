# home

Static site for studexconsulting.eu (Spanish by default, `ca-*` Catalan, `en-*` English).

## Files for AI assistants

`llms.txt`, `llms-full.txt` and every page's `.md` copy are generated from the HTML. After changing any page, run:

    pip install beautifulsoup4 markdownify
    python3 tools/build_llm.py

`python3 tools/build_llm.py --check` tells you whether they are out of date.

`.nojekyll` must stay: without it GitHub Pages would turn each `.md` into an `.html` with the same name as the real page.

## Fonts and photos

They are served from `assets/fonts` and `assets/img/photos`, so visitors' browsers contact no third party. The cookie policy says so: do not load fonts, images, analytics or embeds from another host without updating `cookies.html`, `privacidad.html` and their translations.
