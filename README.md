# home

Static site for studexconsulting.eu (Spanish by default, `ca-*` Catalan, `en-*` English).

## Files for AI assistants

`llms.txt`, `llms-full.txt` and every page's `.md` copy are generated from the HTML. After changing any page, run:

    pip install beautifulsoup4 markdownify
    python3 tools/build_llm.py

`python3 tools/build_llm.py --check` tells you whether they are out of date.

`.nojekyll` must stay: without it GitHub Pages would turn each `.md` into an `.html` with the same name as the real page.
