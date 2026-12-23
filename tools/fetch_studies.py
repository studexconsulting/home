#!/usr/bin/env python3
"""Refreshes data/studies/*.json, the lists behind the study finder, from the universities' own pages.

    pip install beautifulsoup4 lxml
    python3 tools/fetch_studies.py                 # all of them (several minutes: requests are slow on purpose)
    python3 tools/fetch_studies.py uva             # only one
    python3 tools/fetch_studies.py --cache DIR     # keep the downloaded pages in DIR and reuse them
    python3 tools/build_studies.py                 # then rebuild the finder pages

A fact a university does not publish is left empty, never guessed. Each run prints what is new, what is gone and what
needs a look by hand: FIXUS (once a year, in October) and OVERRIDES (field of a study whose name says nothing).

Only pages that each robots.txt allows are read. Leiden disallows its paged search results, so its studies are found by
following links between study pages, and checked against the full list in the filter of its landing page.
"""
import datetime
import hashlib
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup

DATA = Path(__file__).resolve().parent.parent / "data/studies"
CACHE = None

# --- fields ---------------------------------------------------------------------------------------------------------
# A study gets every field whose pattern is in its name (or in its name in the other language).
FIELDS = {
    "law": r"\blaw\b|\bllm\b|recht|legal|\bcrimin|jurid|human rights|children.s rights|aansprakelijk|arbitration",
    "economics": r"econom|econ\b|business|financ|account|marketing|global markets|management|bedrijf|entrepren|actuar"
                 r"|fisca|\btax|supply|logisti|econometri|operations research|strateg|\bmba|human resource|arbeid,"
                 r"|organi[sz]ational|people, organi|commerc|innovation",
    "politics": r"politi|bestuur|govern|public (admin|pol|manag)|publiek manag|beleid|international (rel|dev|org|pol)"
                r"|development stud|(?<!cyber)(?<!cyber )security (stud|man|pol)|national security|cybersecurity gov"
                r"|diplomac|europe(an|se) (stud|pol|union)|conflict|crisis|democra|peace|war and|migration|terroris",
    "psychology": r"psycholog|psychob|cognit|behaviou?r|\bbrein|\bbrain",
    "society": r"sociol|society|samenleving|maatschappij(?!wetenschappen\))|social|sociale|anthropol|antropol|ethnogra|geogra|planolog|urban"
               r"|city|gender|communicat(?!ie in)|journalis|media|inequal|population",
    "languages": r"langu|\btaal|taalwet|linguis|literat|literary|letterk|translat|neerland|nederlandkunde|nederlands\b"
                 r"|\bdutch(?!-)|english(?!-)|french|german|italian|spanish|russi|slavi|scandinav|arab|hebr|persian"
                 r"|turkish|\bchin|japan|korea|asian|african|latin|middle east|midden-oost|american stud|classics"
                 r"|griek|frans\b|duits|engels|italiaans|spaans|jewish",
    "history": r"histor|geschied|archaeo|archeo|heritage|erfgoed|ancient|oude nabije|oudheid|philosoph|filosof|theolog"
               r"|religi|spiritual|holocaust|egypt|assyrio|classics|godsdienst",
    "arts": r"(?<!liberal )\barts?\b|kunst(?!matig)|music|muziek|film|theat|museum|curat|dramaturg|creative|moving image"
            r"|cultural (econ|anal)",
    "computing": r"comput|informatica|informatik|information (sci|stud|man|tech)|artificial intel|\bai\b|\bdata\b|software"
                 r"|cyber ?sec|network eng|digital (tech|mark)|digitali|digitale wereld|\blogic|mathemat|wiskund|statisti|stochast"
                 r"|algebra|computer",
    "science": r"physic|natuurkun|chemi|scheikun|biolog|biod|biomed|bio-?(pharm|farm)|astronom|sterrenk|nanob|molec"
               r"|life science|earth|ecolog|environment|sustainab|climate|evolution|gravit|quantum|b[eè]ta-gamma"
               r"|future planet|green life|forensic sci|genom|immunity|neurob|analytical sci|matter and energy",
    "health": r"medic|medis|geneesk|health|gezond|zorg|clinical (tech|res)|klinische tech|pharm|farma|vitality|infection"
              r"|neuro(?!econ)|genomics|tandheel|biomed",
    "education": r"leraar|teach|educati|onderwijs|pedagog|pabo|child (dev|stud)|child development|jeugdhulp|opvoed"
                 r"|leerprob|youth",
    "interdisciplinary": r"liberal arts|interdisciplin|future planet|arts and sciences|natural and social sciences",
}
# Studies whose name says nothing, or the wrong thing: {"end of its url": ["field", ...]}
OVERRIDES = {
    # Leiden
    "/international-justice-ba": ["law", "politics", "interdisciplinary"],
    "/violence-interventions-and-policing": ["politics"],
    "/crisis-and-security-management": ["politics"],
    "/technical-medicine/imaging--intervention": ["health", "science"],
    "/technical-medicine/sensing--stimulation": ["health", "science"],
    "/bachelor/international-studies": ["politics", "languages", "history"],
    "/peace-justice-and-development": ["law", "politics"],
    "/political-science/dutch-politics": ["politics"],
    "/creative-intelligence--technology": ["computing", "arts"],
    # UvA
    "/bachelorsprogrammes/politics-psychology-law-and-economics": ["politics", "psychology", "law", "economics"],
    "/bachelorsprogrammes/science-technology-and-innovation": ["science", "economics", "interdisciplinary"],
    "/complex-systems-and-policy": ["computing", "politics"],
    "/masters-programmes/communication-and-information": ["society", "languages"],
    # Erasmus
    "/master/dubbele-master-toga-aan-de-maas": ["law"],
    "/master/power-publics-and-engagement": ["society", "politics"],
    "/master/societal-transitions": ["society", "politics"],
    "/post-master/master-city-developer": ["economics", "society"],
    "/bachelor/management-international-social-challenges": ["politics", "society"],
}

# Bachelor's with limited places for 2027-28, from the universities' own pages (December 2026).
# "en": only the English-taught track has them.
FIXUS = {
    # universiteitleiden.nl/en/education/admission-and-application/bachelors/application-deadlines
    "leiden": {n: True for n in (
        "Biomedische wetenschappen", "Klinische Technologie", "Criminologie", "Nationale en Internationale Politiek",
        "International Relations and Organisations", "Geneeskunde", "Politicologie", "Psychology")},
    # each study's own page
    "uva": {"psychology": True, "psychobiology": True, "biomedical-sciences": True, "business-administration": "en",
            "economics--business-economics": "en", "political-science": "en", "geneeskunde": True, "tandheelkunde": True},
    # each study's own page: "numerus fixus" and a deadline of 15 January
    "erasmus": {n: True for n in (
        "criminologie", "geneeskunde", "klinische-technologie", "psychologie", "international-bachelor-psychology",
        "bachelor-international-business-administration", "international-bachelor-economics-and-business-economics")},
}


# --- helpers --------------------------------------------------------------------------------------------------------
def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def get(url):
    """The html of a page, or None if it does not exist."""
    file = CACHE and CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".html")
    if file and file.exists():
        code = Path(f"{file}.url").read_text()[:3]
        body = file.read_text(encoding="utf-8", errors="replace")
    else:
        for wait in (1, 5, 20):
            r = subprocess.run(["curl", "-sSL", "--compressed", "-m", "40", "-w", "\n%{http_code}", url],
                               capture_output=True, text=True, errors="replace")
            body, _, status = r.stdout.rpartition("\n")
            code = status[:3]
            if code[:1] in "24" and code != "429":
                break
            time.sleep(wait)
        else:
            print(f"  could not read {url}: {clean(r.stderr) or code}")
            return None
        if file:
            file.write_text(body, encoding="utf-8")
            Path(f"{file}.url").write_text(f"{code} {url}")
    return body if code == "200" else None


def get_all(urls, workers=3):
    urls = list(dict.fromkeys(urls))
    with ThreadPoolExecutor(workers) as pool:
        return dict(zip(urls, pool.map(get, urls)))


def parse(html):
    """Parsing dominates the running time, so drop what never holds a fact first."""
    html = re.sub(r"<(script|style|svg|noscript|picture)\b.*?</\1>", "", html or "", flags=re.S)
    return BeautifulSoup(html, "lxml")


def facts(soup):
    """The first <dl> of a study page: {"duration": "3 years", ...}"""
    out = {}
    for dt in soup.select("dl")[0].select("dt") if soup.select("dl") else []:
        dd = dt.find_next_sibling("dd")
        out[clean(dt.get_text(" ")).lower()] = clean(dd.get_text(" ")) if dd else ""
    return out


def first(found, *names):
    return next((found[n] for n in names if found.get(n)), "")


def years(text):
    """Full-time length in years; two numbers if it depends on the specialisation."""
    text = re.sub(r"\([^)]*\)", "", re.sub(r"\(part-time\)", "PART", text, flags=re.I)).lower().replace(",5", ".5")
    text = re.sub(r"\bor\b[^,]*part\b|, *\d[^,]*\(?pt\)?|\. .*", "", text)
    text = re.sub(r"\bone\b", "1", text)
    months = re.search(r"(\d+) (?:months|maanden)", text)
    if months:
        found = [int(months.group(1)) / 12]
    else:
        m = re.search(r"([\d.]+)(?: ?(?:years?|jaar)?,? ?(?:or|of|-|–) ?([\d.]+))? ?(?:year|jaar|jaren)", text)
        found = [float(n) for n in m.groups() if n] if m else []
    return [int(n) if n == int(n) else round(n, 1) for n in found]


LANGUAGES = {"nl": r"dutch|nederlands", "en": r"english|engels", "de": r"german|duits", "fr": r"french|frans",
             "it": r"italian|italiaans", "es": r"spanish|spaans", "pt": r"portugu", "ja": r"japan",
             "own": r"language of the study|taal van (de )?opleiding|doeltaal"}


def languages(text):
    text = re.sub(r"\([^)]*\)|\. .*", "", text).lower()
    return [code for code, pattern in LANGUAGES.items() if re.search(pattern, text)]


CITIES = {"leiden": "leiden", "denhaag": "hague|den haag|social studies", "delft": "delft", "rotterdam": "rotterdam",
          "amsterdam": "amsterdam", "online": "online"}


def cities(text):
    return [key for key, pattern in CITIES.items() if re.search(pattern, text.lower())]


def fields(name, url):
    for end, chosen in OVERRIDES.items():
        if url.endswith(end):
            return chosen
    return [f for f, pattern in FIELDS.items() if re.search(pattern, name, re.I)]


def study(name, url, level, **more):
    """One entry of a list. Empty facts are kept empty."""
    entry = {"name": name, "url": url, "level": level, "degree": "", "kind": "", "languages": [], "english": False,
             "cities": [], "years": [], "alt": "", **more}
    entry["fields"] = fields(f"{name} {entry['alt']}", url)
    entry["fixus"] = level == "bachelor" and more.get("fixus", False)
    return entry


# --- Leiden ---------------------------------------------------------------------------------------------------------
LEIDEN = "https://www.universiteitleiden.nl"
LEIDEN_ROOTS = {"en": LEIDEN + "/en/education/study-programmes", "nl": LEIDEN + "/onderwijs/opleidingen"}
LEIDEN_STUDY = re.compile(r"^(?:https://www\.universiteitleiden\.nl)?((?:/en/education/study-programmes|/onderwijs/opleidingen)"
                          r"/(bachelor|master)/[^/?#]+(?:/[^/?#]+)?)/?$")
# Links that are part of a study's own pages, not another study
LEIDEN_SUBPAGE = re.compile(
    r"/(brochure|why|waarom|about|over-de|programme-str|admission|toelating|career|carr|student-?life|student-exp"
    r"|studenten|contact|information|get-to|chat|after-grad|na-de|na-het|na-je|extra|matching|tuition|application"
    r"|masters?-app|pre-+master|premaster|meet|events|agenda|ervaring|experience|kennismak|maak-kennis"
    r"|studieprogramma|programma|frequently|faq|veelgestelde|parttime|fulltime|ready-for|klaar-voor|nieuws|news|required"
    r"|february-start|voorlicht|international-students|study-abroad|honours|alumni|staff|sign-up|aanmeld|deadlin"
    r"|continuing|blended|ontdek)")
# Studies in Leiden's list that no page read here links to
LEIDEN_UNLINKED = ["/en/education/study-programmes/master/" + path for path in (
    "child-law", "cyber-security", "european-and-international-business-law", "european-and-international-human-rights-law",
    "international-civil-and-commercial-law", "international-dispute-settlement-and-arbitration", "international-financial-law",
    "law-and-digital-technologies", "public-international-law", "public-international-law/peace-justice-and-development",
    "public-international-law/international-criminal-law", "technical-medicine", "technical-medicine/imaging--intervention",
    "technical-medicine/sensing--stimulation", "transfusion-medicine-and-cellular-and-tissue-therapies",
)] + ["/onderwijs/opleidingen/master/public-international-law/international-criminal-law"]
DEGREE = re.compile(r"\((?:(advanced|research) )?((?:BA|BSc|MA|MSc|LL\.? ?[BM]\.?)(?:[/&](?:BA|BSc|MA|MSc|BEd))?)\b\.?[^()]*\)", re.I)
SPELL = {"ba": "BA", "bsc": "BSc", "ma": "MA", "msc": "MSc", "bed": "BEd", "llb": "LLB", "llm": "LLM"}


def leiden_name(title):
    """'Asian Studies (research) (MA)' -> ('Asian Studies', 'MA', 'research')"""
    kind = "advanced" if re.search(r"\(advanced", title, re.I) else "research" if re.search(r"\(research", title, re.I) else ""
    m = DEGREE.search(title)
    degree = "/".join(SPELL[re.sub(r"[. ]", "", d).lower()] for d in re.split("[/&]", m.group(2))) if m else ""
    name = re.sub(r"\((\d+) ?EC\)", r"(\1 EC)", re.sub(r"\((research|specialisation|specialisatie)\)", "", DEGREE.sub("", title), flags=re.I))
    return clean(name), degree, kind


def leiden():
    landing = {lang: parse(get(root)) for lang, root in LEIDEN_ROOTS.items()}
    names = {}
    for lang, soup in landing.items():
        for option in soup.select("select[name=education] option"):
            if option.get("value"):
                names.setdefault(option["value"], {})[lang] = clean(option.get_text())

    def links(soup):
        for a in soup.select("a[href]"):
            m = LEIDEN_STUDY.match(a["href"])
            if m and not LEIDEN_SUBPAGE.search(m.group(1).split(m.group(2), 1)[1]):
                yield LEIDEN + m.group(1)

    todo = set(previous("leiden")) | {LEIDEN + path for path in LEIDEN_UNLINKED} | {url for soup in landing.values() for url in links(soup)}
    todo |= {url for html in get_all(leiden_campaign()).values() for url in links(parse(html))}
    seen, pages = set(), {}
    while todo:
        print(f"  reading {len(todo)} pages", flush=True)
        seen |= todo
        found = {url: parse(html) for url, html in get_all(sorted(todo)).items() if html}
        pages.update(found)
        todo = {url for soup in found.values() for url in links(soup)} - seen

    # A study page is one whose title is in the university's own list
    by_title = {"en": {}, "nl": {}}
    for url, soup in sorted(pages.items(), key=lambda p: (p[0].count("/"), p[0])):
        title = re.sub(r" - (Leiden University|Universiteit Leiden)$", "", clean(soup.title.get_text())) if soup.title else ""
        by_title["en" if "/en/" in url else "nl"].setdefault(title.lower(), url)
    chosen, unmatched = {}, []
    for title in names.values():
        found = {lang: by_title[lang].get(title.get(lang, "").lower()) for lang in by_title}
        url = found["en"] or found["nl"]
        if url:
            chosen.setdefault(url, (title, found))
        else:
            unmatched.append(title.get("en") or title["nl"])

    out, taken = [], set()
    for url, (title, found) in sorted(chosen.items(), key=lambda c: ("/en/" not in c[0], c[0].count("/"), c[0])):
        level = LEIDEN_STUDY.match(url).group(2)
        name, degree, kind = leiden_name(title.get("en" if found["en"] else "nl") or title["en"])
        other = leiden_name(title.get("nl" if found["en"] else "en", ""))[0]
        same = {(n.lower(), level, kind) for n in (name, other) if n}
        if same & taken:        # the page of a track with the name of its study
            continue
        taken |= same
        here, there = facts(pages[url]), facts(pages[found["nl"]]) if found["nl"] else {}
        parent = pages.get(url.rsplit("/", 1)[0])
        sources = [here, there, facts(parent) if parent else {}]    # a specialisation that states nothing has its study's facts

        spoken, dutch_site = (languages(first(f, "language", "language of instruction", "voertaal", "taal")) for f in (here, there))
        english = "en" in spoken and "nl" not in spoken
        if found["en"] and dutch_site:
            if not spoken or other == name:     # no English name of its own: the Dutch page knows best
                spoken, english = dutch_site, dutch_site == ["en"]
            else:                               # each page states its own track
                spoken = [code for code in LANGUAGES if code in spoken + dutch_site]
        elif not spoken:
            spoken = languages(first(sources[2], "language", "voertaal", "taal"))
            english = spoken == ["en"]

        def stated(read, *labels):
            return next((x for x in (read(first(f, *labels)) for f in sources) if x), [])

        out.append(study(
            name, url, level, degree=degree, kind=kind, alt="" if other == name else other, languages=spoken, english=english,
            cities=stated(cities, "city", "location", "stad", "locatie"), years=stated(years, "duration", "duur"),
            fixus=any(n.lower() in (name.lower(), other.lower()) for n in FIXUS["leiden"])))
    print(f"  {len(unmatched)} names in the filter have no study page (old studies, or tracks of a listed one): {'; '.join(unmatched)}")
    return out


def leiden_campaign():
    """The 'interests' pages, which link studies the landing page does not."""
    areas = ("democratie-recht-en-overheid", "economie-financien-en-organisatie", "gezondheid-zorg-en-leefomgeving",
             "mens-gedrag-en-maatschappij", "natuur-data-en-innovatie", "taal-en-wereldbeeld")
    return [f"{LEIDEN}/campagne/{level}/opleidingen/{area}" for level in ("bachelor", "master") for area in areas]


# --- UvA ------------------------------------------------------------------------------------------------------------
UVA = "https://www.uva.nl"


def uva_translation(html):
    """Path of the same study in the other language, from the page's own data."""
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', html or "", re.S)
    data = json.loads(m.group(1)) if m else []
    for node in data:
        if isinstance(node, dict) and set(node) == {"language", "translations"} and isinstance(data[node["translations"]], list):
            for ref in data[node["translations"]]:
                if isinstance(ref, int) and isinstance(data[ref], dict) and "urlSlug" in data[ref]:
                    return data[data[ref]["urlSlug"]]
    return None


def uva():
    lists = {"en": {"bachelor": "/en/bachelors/bachelorsprogrammes", "master": "/en/masters/masters-programmes"},
             "nl": {"bachelor": "/bachelor/bacheloropleidingen", "master": "/master/masteropleidingen"}}
    cards = {"en": {}, "nl": {}}
    for lang, levels in lists.items():
        for level, path in levels.items():
            for link in parse(get(UVA + path)).select("a.web-listitem__link"):
                meta = [clean(m.get_text(" ")) for m in link.parent.select(".web-listitem__meta")]
                href = link["href"].removeprefix(UVA)
                cards[lang][href] = (clean(link["aria-label"]), level, languages(" ".join(meta)))
    pages = get_all([h if h.startswith("http") else UVA + h for h in list(cards["en"]) + list(cards["nl"])], 4)
    page = lambda href: pages.get(href if href.startswith("http") else UVA + href)
    twin = {}
    for href in cards["nl"]:
        other = uva_translation(page(href))
        twin[href if href in cards["en"] else other] = href
    out = []
    for lang, href in [("en", h) for h in cards["en"]] + [("nl", h) for h in cards["nl"] if h not in twin.values() or h not in cards["en"]]:
        name, level, spoken = cards[lang][href]
        if lang == "nl" and any(t == href and e in cards["en"] for e, t in twin.items()):
            continue
        dutch = cards["nl"].get(twin.get(href), ("", level, []))
        both = [code for code in LANGUAGES if code in spoken + dutch[2]]
        text = clean(re.sub(r"<script.*?</script>|<[^>]+>", " ", page(href) or "", flags=re.S))
        length = re.search(r"\d+ ?EC[^,]{0,8}, (\d+ (?:months|maanden))", text)
        degree = re.search(r"(?:Degree programme|Graad|Studietitel|Opleiding) (Research )?(BA|BSc|MA|MSc|LLM|LLB)\b", text)
        kind = "research" if re.search(r"\bresearch\)|research master", name, re.I) or (degree and degree.group(1)) else ""
        plain = clean(re.sub(r"\((?:research|MSc|LLM)\)", "", name, flags=re.I))
        out.append(study(
            plain, href if href.startswith("http") else UVA + href, level, degree=degree.group(2) if degree else "", kind=kind,
            alt="" if dutch[0] == name else dutch[0].removesuffix(f" ({plain})"), languages=both, english="en" in cards["en"].get(href, ("", "", []))[2],
            cities=["amsterdam"], years=years(length.group(1)) if length else [], fixus=FIXUS["uva"].get(href.rsplit("/", 1)[1], False)))
    return out


# --- Erasmus --------------------------------------------------------------------------------------------------------
EUR = "https://www.eur.nl"


def erasmus():
    cards = {}
    for prefix, words in (("/en/education/{}/overview", "en"), ("/onderwijs/{}/overzicht", "nl")):
        for level in ("bachelor", "master"):
            for n in range(40):
                items = parse(get(EUR + prefix.format(level) + f"?page={n}")).select(".teaser")
                items = [i for i in items if i.select_one("a.teaser__link") and i.select(".teaser__metadata")]
                if not items:
                    break
                for item in items:
                    link = item.select_one("a.teaser__link")
                    cards[link["href"]] = (clean(link.get_text(" ")), level, clean(item.select_one(".teaser__metadata").get_text(" ")))
    pages = get_all((EUR + h for h in cards), 4)
    out, done = [], set()
    for href, (name, level, meta) in cards.items():          # English versions come first
        soup = parse(pages[EUR + href])
        versions = {l["hreflang"]: l["href"].removeprefix(EUR) for l in soup.select("link[rel=alternate][hreflang]")}
        if href in done or href.replace("/en/", "/") in done or versions.get("nl") in done:
            continue
        done |= {href, href.replace("/en/", "/"), versions.get("nl") or href}
        found = facts(soup)
        spoken = languages(first(found, "instruction language", "voertaal") or meta)
        kind = {"research master": "research", "post-master": "advanced"}.get(first(found, "type").lower(), "")
        if "/post-master/" in href:
            kind = "advanced"
        slug = href.rsplit("/", 1)[1]
        place = first(found, "location", "locatie")
        url = EUR + (href if "en" in spoken else versions.get("nl") or href.replace("/en/", "/"))
        out.append(study(
            name, url, level, degree="/".join(d.strip() for d in first(found, "degree", "diploma").split(",")), kind=kind,
            languages=spoken, english="en" in spoken and ("nl" not in spoken or "fully taught in English" in soup.get_text()), cities=cities(place) or ["rotterdam"],
            years=years(first(found, "duration", "tijdsduur") or meta), fixus=FIXUS["erasmus"].get(slug, False)))
    return out


# --- run ------------------------------------------------------------------------------------------------------------
UNIVERSITIES = {"leiden": leiden, "uva": uva, "erasmus": erasmus}


def previous(key):
    file = DATA / f"{key}.json"
    return {s["url"]: s for s in json.loads(file.read_text(encoding="utf-8"))["studies"]} if file.exists() else {}


def main(argv):
    global CACHE
    if "--cache" in argv:
        CACHE = Path(argv.pop(argv.index("--cache") + 1))
        CACHE.mkdir(parents=True, exist_ok=True)
        argv.remove("--cache")
    for key in argv or UNIVERSITIES:
        print(key)
        old, new = previous(key), UNIVERSITIES[key]()
        for s in new:
            if not s["fields"]:
                print(f"  no field, add it to OVERRIDES: {s['name']}  {s['url']}")
        urls = {s["url"] for s in new}
        for url in old.keys() - urls:
            print(f"  gone: {old[url]['name']}  {url}")
        if old:
            for s in new:
                if s["url"] not in old:
                    print(f"  new: {s['name']}  {s['url']}")
        new.sort(key=lambda s: (s["level"], s["name"].lower(), s["url"]))
        rows = ",\n".join("    " + json.dumps({k: v for k, v in s.items() if v or k in ("languages", "fields", "years", "cities")}, ensure_ascii=False) for s in new)
        checked = datetime.date.today().isoformat()
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / f"{key}.json").write_text(f'{{\n  "checked": "{checked}",\n  "studies": [\n{rows}\n  ]\n}}\n', encoding="utf-8")
        print(f"  {len(new)} studies")


if __name__ == "__main__":
    main(sys.argv[1:])
