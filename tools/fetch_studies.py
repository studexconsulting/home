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
following links between study pages, and checked against the full list in the filter of its landing page. Utrecht disallows
every address with a "?"; its lists do not need any. Some of Maastricht's post-master's pages send visitors to the site of
another school: those sites are not read, and the facts come from the card in Maastricht's own list.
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
    "law": r"\blaws?\b|\bllm\b|(?<!ut)recht|legal|\bcrimin|jurid|human rights|children.s rights|aansprakelijk|arbitration",
    "economics": r"econom|econ\b|business|financ|account|marketing|global markets|bedrijf|entrepren|actuar"
                 r"|(?<!water )(?<!coastal )management"
                 r"|fisca|\btax|supply|logisti|econometri|operations research|strateg|\bmba|human resource|arbeid,"
                 r"|organi[sz]ational|people, organi|commerc|innovation|controlling|audit|real estate",
    "politics": r"politi|bestuur|govern|public (admin|pol|manag|aff)|publiek manag|beleid|international (rel|dev|org|pol)"
                r"|development stud|(?<!cyber)(?<!cyber )security (stud|man|pol)|national security|cybersecurity gov"
                r"|diplomac|europe(an|se) (stud|pol|union)|conflict|crisis|democra|peace|war and|migration|terroris",
    "psychology": r"psycholog|psychob|cognit|behaviou?r|\bbrein|\bbrain",
    "society": r"sociol|society|samenleving|maatschappij(?!wetenschappen\))|social|sociale|anthropol|antropol|ethnogra|geogra|planolog|urban"
               r"|city|gender|(?<!educatie en )(?<!education and )communicat(?!ie in)|journalis|media|televis|inequal|population"
               r"|ethnic|spatial",
    "languages": r"langu|\btaal|taalwet|linguis|literat|literary|letterk|translat|neerland|nederlandkunde|nederlands\b(?! recht)"
                 r"|\bdutch(?!-| taught| law)|english(?!-| taught)|french|german|italian|spanish|russi|slavi|scandinav|arab|hebr"
                 r"|persian|turkish|\bchin|japan|korea|asian|african|latin|middle east|midden-oost|american stud|classics"
                 r"|griek|frans\b|duits|engels|italiaans|spaans|jewish",
    "history": r"histor|geschied|archaeo|archeo|heritage|erfgoed|ancient|oude nabije|oudheid|philosoph|filosof|theolog"
               r"|religi|spiritual|holocaust|egypt|assyrio|classics|godsdienst|ethics|mediev",
    "arts": r"(?<!liberal )\barts?\b|kunst(?!matig)|music|muziek|film|theat|museum|curat|dramaturg|creative|moving image"
            r"|cultural (econ|anal)",
    "computing": r"comput|informati[ck]|informatiek|(?<!communication and )(?<!communication & )information (sci|stud|man|tech|sys)"
                 r"|(artificial|kunstmatige) intel|\bai\b|\bdata\b|software"
                 r"|cyber ?sec|network eng|digital (tech|mark)|digitali|digitale wereld|\blogic|mathemat|wiskund|statisti|stochast"
                 r"|algebra|computer",
    "science": r"physic|natuurkun|chemi|scheikun|biolog|biod|biomed|bio-?(pharm|farm)|astronom|sterrenk|\bnano|molec"
               r"|life science|earth|ecolog|environment|sustainab|climate|evolution|gravit|quantum|b[eè]ta(-gamma|wetens)"
               r"|future planet|green life|forensic sci|genom|immunity|neurob|analytical sci|matter and energy|energy sci"
               r"|(aard|natuur)wetens|marine|water (tech|man)|bio(based|tech|fabr|inf)|regenerative"
               r"|(?<!software )(?<!network )(?<!data )engineering",
    "health": r"medic|medis|geneesk|health|gezond|zorg|clinical (tech|res)|klinische tech|pharm|farma|vitality|infection"
              r"|neuro(?!econ)|genomics|tandheel|biomed|epidemiol|fysiother|verpleging|movement sci|bewegingsw|cancer",
    "education": r"leraar|teach|educati|onderwijs|pedagog|pabo|child (dev|stud)|child development|jeugdhulp|opvoed"
                 r"|leerprob|youth",
    "interdisciplinary": r"liberal arts|interdisciplin|future planet|arts and sciences|natural and social sciences"
                         r"|university college",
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
    # Utrecht
    "/bachelors/taal-en-cultuurstudies": ["languages", "history", "arts"],
    "/masters/bio-inspired-innovation": ["science", "economics"],
    "/masters/biofabrication": ["science", "health"],
    "/masters/development-and-socialisation-childhood-and-adolescence": ["psychology", "society", "education"],
    "/masters/drug-innovation": ["health", "science"],
    "/masters/game-and-media-technology": ["computing"],
    "/masters/geographical-information-management-and-applications-gima": ["society", "computing"],
    "/masters/medical-humanities-geesteswetenschappelijke-en-geneeskundige-perspectieven-op-zorg-en-gezondheid": ["health", "history"],
    "/masters/science-and-business-management": ["science", "economics"],
    "/masters/science-education-and-communication": ["science", "education"],                                       # and Groningen
    # Groningen
    "/masters/clinical-linguistics-emcl-research": ["languages", "health"],
    "/masters/development-planning-and-infrastructure-management-dualdegree": ["society"],
    "/masters/digital-humanities": ["computing", "languages", "history"],
    "/masters/environmental-and-infrastructure-planning": ["society", "science"],
    "/masters/history-of-architecture-and-urbanism": ["history", "arts", "society"],
    "/masters/natural-language-processing-research": ["computing", "languages"],
    "/masters/real-estate-studies": ["economics", "society"],
    "/masters/speech-technology": ["computing", "languages"],
    "/masters/spiritual-care": ["history", "health"],
    "/masters/systems-and-control": ["science", "computing"],
    "/masters/technology-law-and-innovation": ["law"],
    "/masters/writing-editing-and-mediating": ["languages", "society"],
    # Maastricht
    "/programmes/advanced-master-privacy-cybersecurity-and-data-management-llm": ["law", "computing"],
    "/programmes/brain-science": ["psychology", "science"],
    "/programmes/business-analytics": ["economics", "computing"],
    "/programmes/business-intelligence-and-smart-services": ["economics", "computing"],
    "/programmes/cultures-arts-science-and-technology-research": ["arts", "society"],
    "/programmes/digital-society": ["society", "computing"],
    "/programmes/executive-master-cultural-leadership": ["arts", "economics"],
    "/programmes/global-studies": ["politics", "society"],
    "/programmes/human-decision-science": ["psychology", "economics"],
    "/programmes/imaging-engineering": ["science", "health"],
    "/programmes/learning-and-development-organisations": ["education", "economics"],
    "/programmes/maastricht-science-programme": ["science", "interdisciplinary"],
    "/programmes/nederlands-recht-arbeid-sociale-zekerheid-en-gezondheid": ["law"],
    "/programmes/physician-clinical-researcher": ["health", "science"],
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
    # uu.nl/en/bachelors/general-information/how-to-apply/limited-enrolment (others select too, but their places are not limited)
    "utrecht": {n: True for n in (
        "biomedische-wetenschappen", "diergeneeskunde", "farmacie", "pharmacy-college-of-pharmaceutical-sciences", "geneeskunde",
        "psychologie")},
    # each study's own page: "numerus fixus" and a deadline of 15 January
    "groningen": {n: True for n in ("medicine", "dentistry", "international-business", "psychologie-nl", "psychology-en")},
    # the cards of maastrichtuniversity.nl/education/bachelor/programmes: "Numerus Fixus"
    "maastricht": {n: True for n in ("brain-science", "european-law-school", "international-business", "medicine", "psychology")},
}


# --- helpers --------------------------------------------------------------------------------------------------------
def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def get(url, follow=True):
    """The html of a page, or None if it does not exist (or, without follow, if it sends visitors to another one)."""
    file = CACHE and CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".html")
    if file and file.exists():
        code = Path(f"{file}.url").read_text()[:3]
        body = file.read_text(encoding="utf-8", errors="replace")
    else:
        for wait in (1, 5, 20):
            r = subprocess.run(["curl", "-sSL" if follow else "-sS", "--compressed", "-m", "40", "-w", "\n%{http_code}", url],
                               capture_output=True, text=True, errors="replace")
            body, _, status = r.stdout.rpartition("\n")
            code = status[:3]
            if code[:1] in "234" and code != "429":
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
    for n, word in enumerate(("one", "two", "three", "four"), 1):
        text = re.sub(rf"\b{word}\b", str(n), text)
    months = re.search(r"(\d+) (?:months|maanden)", text)
    if months:
        found = [int(months.group(1)) / 12]
    else:
        m = re.search(r"([\d.]+)(?: ?(?:years?|jaar)?,? ?(?:or|of|-|–) ?([\d.]+))?[ -]?(?:year|jaar|jaren)", text)
        found = [float(n) for n in m.groups() if n] if m else []
    return [int(n) if n == int(n) else round(n, 1) for n in found]


LANGUAGES = {"nl": r"dutch|nederlands", "en": r"english|engels", "de": r"german|duits", "fr": r"french|frans",
             "it": r"italian|italiaans", "es": r"spanish|spaans", "pt": r"portugu", "ja": r"japan",
             "own": r"language of the study|taal van (de )?opleiding|doeltaal", "multi": r"multilingual|meertalig"}


def languages(text):
    text = re.sub(r"\([^)]*\)|\. .*", "", text).lower()
    return [code for code, pattern in LANGUAGES.items() if re.search(pattern, text)]


CITIES = {"leiden": "leiden", "denhaag": "hague|den haag|social studies", "delft": "delft", "rotterdam": "rotterdam",
          "amsterdam": "amsterdam", "utrecht": "utrecht", "middelburg": "middelburg", "groningen": "groningen",
          "leeuwarden": "leeuwarden", "maastricht": "maastricht", "venlo": "venlo", "heerlen": "heerlen", "sittard": "sittard",
          "online": "online"}


def cities(text):
    return [key for key, pattern in CITIES.items() if re.search(pattern, text.lower())]


DEGREES = {"BA": "Bachelor of Arts", "BSc": "Bachelor of Science", "LLB": "Bachelor of Laws", "MA": "Master of Arts",
           "MSc": "Master of Science", "LLM": "Master of Laws"}


def degrees(text):
    """'BA (Bachelor of Arts) / BSc (Bachelor of Science)' -> 'BA/BSc'"""
    return "/".join(short for short, long in DEGREES.items() if re.search(rf"\b{short}\b|{long}", text))


def other_name(name, english, dutch):
    """The name that a university's list gives in the other language, if it says anything new."""
    def plain(text):
        return re.sub(r"[^a-z]", "", re.sub(r"^DDM | - (voltijd|deeltijd)$", "", text).lower().replace("&", "and"))
    def words(text):
        return set(re.findall(r"\w+", text.lower())) - {"research"}
    if plain(english) == plain(dutch) or dutch.startswith("DDM"):       # DDM: a dual degree, whose name is always English
        return ""
    return next((n for n in (english, dutch) if plain(n) not in plain(name) and not words(n) <= words(name)), "")


def fields(name, url):
    for end, chosen in OVERRIDES.items():
        if url.split("?")[0].rstrip("/").endswith(end):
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


def split_title(title):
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
        name, degree, kind = split_title(title.get("en" if found["en"] else "nl") or title["en"])
        other = split_title(title.get("nl" if found["en"] else "en", ""))[0]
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


# --- Utrecht --------------------------------------------------------------------------------------------------------
UU = "https://www.uu.nl"
# Research master's that say so on their page but not in their degree
UU_RESEARCH = ("/ancient-medieval-and-renaissance-studies", "/modern-and-contemporary-history")


def utrecht():
    cards = {}
    for path, level in (("/en/bachelors/bachelorsprogrammes", "bachelor"), ("/bachelors/bacheloropleidingen", "bachelor"),
                        ("/en/masters/masters-programmes", "master"), ("/masters/masterprogrammas", "master")):
        for link in parse(get(UU + path)).select("a.list-item__title"):         # English versions come first
            cards.setdefault(link["href"], (clean(link.get_text(" ")), level))
    pages = {url.removeprefix(UU): parse(html) for url, html in get_all((UU + h for h in cards), 4).items()}
    dutch = {h: h.removeprefix("/en") for h in cards if h.startswith("/en/")}   # its Dutch version, unless the pages know better
    for href, soup in pages.items():
        for link in soup.select("link[rel=alternate][hreflang]"):
            other = link["href"].removeprefix(UU)
            if link["hreflang"] == "nl" and href.startswith("/en/"):
                dutch[href] = other
            elif link["hreflang"] == "en" and not href.startswith("/en/"):
                dutch[other] = href
    out = []
    copies = {h for e, d in dutch.items() if e in cards for h in (d, e.removeprefix("/en"))}
    for href, (title, level) in cards.items():
        if href in copies:
            continue
        here, there = facts(pages[href]), facts(pages[dutch[href]]) if dutch.get(href) in pages else {}
        name, _, kind = split_title(title)
        degree = first(here, "degree:", "diploma:")
        if "(research)" in degree.lower() or href.endswith(UU_RESEARCH):
            kind = "research"
        elif "Postgraduate" in name:
            kind = "advanced"
        spoken, dutch_site = (languages(first(f, "language of instruction:", "voertaal:")) for f in (here, there))
        out.append(study(
            name, UU + href, level, degree=degrees(degree), kind=kind,
            alt=other_name(name, name, split_title(cards[dutch[href]][0])[0]) if dutch.get(href) in cards else "",
            languages=[code for code in LANGUAGES if code in spoken + dutch_site],
            english="en" in spoken and ("nl" not in spoken or href.startswith("/en/")),
            cities=["middelburg" if "roosevelt" in href else "utrecht"], years=years(first(here, "study duration:", "studieduur:")),
            fixus=FIXUS["utrecht"].get(href.rsplit("/", 1)[1], False)))
    return out


# --- Groningen ------------------------------------------------------------------------------------------------------
RUG = "https://www.rug.nl"


def groningen_name(title, kind):
    """'Finance', the title of a dual degree -> 'Finance (dual degree)'"""
    name = re.sub(r"^(MSc|Master) | \((EN|NL|\d+ EC)\)", "", title).replace("(EM)", "(Erasmus Mundus)")
    name = name.replace("Psychological: ", "Psychology: ").replace("Jeugd: Beleid", "Jeugd, Beleid")    # slips of the page
    double = re.match(r"(dual|double) degree", kind, re.I)
    return f"{name} ({double.group().lower()})" if double else name


def groningen():
    def links(path):
        for link in parse(get(RUG + path)).select("li.rug-list--bullets__item a[href]"):
            m = re.match(r"/((bachelor|master)s/[^/!?#]+)", link["href"])
            if m and not m.group(1).endswith("-parttime"):      # the same study over more years
                yield f"/{m.group(1)}/", m.group(2), clean(link.get_text(" ")).removesuffix(" (in het Engels)")

    cards = {}
    for path in ("/bachelors/alphabet", "/masters/alphabetical"):
        for lang in ("en", "nl"):
            for href, level, name in links(f"{path}?lang={lang}"):
                cards.setdefault(href, {"level": level, "en": "", "nl": ""})[lang] = name
    in_english = {href for level in ("bachelors", "masters") for href, *_ in links(f"/{level}/in-english?lang=en")}
    pages = get_all((f"{RUG}{h}?lang=en" for h in cards), 4)
    out = []
    for href, card in cards.items():
        soup = parse(pages[f"{RUG}{href}?lang=en"])
        found = facts(soup)
        kind, degree = first(found, "course type", "type opleiding"), first(found, "degree", "titel/graad")
        name = groningen_name(clean(soup.h1.get_text(" ")), kind)
        spoken = languages(first(found, "language of instruction", "voertaal"))
        why = " ".join(h.get_text(" ") for h in soup.select("h2") if re.match(r"\s*(Why study|Waarom)", h.get_text(" ")))
        out.append(study(
            name, RUG + href + ("?lang=en" if soup.select_one("link[rel=alternate][hreflang=en]") else ""), card["level"],
            degree=degrees(degree), kind="research" if "Research" in kind or "(research)" in degree.lower() else "",
            alt=other_name(name, card["en"], card["nl"]), languages=spoken,
            english="en" in spoken and ("nl" not in spoken or href in in_english), cities=cities(why) or ["groningen"],
            years=years(first(found, "duration", "duur")), fixus=FIXUS["groningen"].get(href.split("/")[2], False)))
    return out


# --- Maastricht -----------------------------------------------------------------------------------------------------
UM = "https://www.maastrichtuniversity.nl"
UM_LENGTH = re.compile(r"(?:This is an? |This |The |takes |your )(\w+[- ]years?)\b")


def maastricht_name(title):
    """'Advanced Master in Privacy (LLM)' -> ('Privacy', 'LLM', 'advanced')"""
    name, degree, kind = split_title(title.replace(" | ", ": "))
    advanced = re.match(r"Advanced Master (in )?", name)
    return (name[advanced.end():], degree, "advanced") if advanced else (name, degree, kind)


def maastricht_degree(text, name, level):
    """The degree of the study itself: its pages also mention the ones that can follow it."""
    own = re.findall(rf"[^.]*\bdegree\b[^.]*|\b[A-Z]\w+ in {re.escape(name)}", text)
    return "/".join(d for d in degrees(" ".join(own)).split("/") if DEGREES.get(d, "").startswith(level.title()))


def maastricht():
    def cards(path):
        for n in range(30):
            page = parse(get(UM + path + (f"?page={n}" if n else "")))
            items = [item for item in page.select("main article") if item.select_one("h2 a[href]")]
            if not items:
                return
            for item in items:
                link = item.select_one("h2 a[href]")
                yield link["href"], clean(link.get_text(" ")), clean(item.select("div.tw\\:flex-wrap")[-1].get_text(" "))

    dutch = {UM + href: maastricht_name(title)[0]
             for level in ("bachelor", "master") for href, title, _ in cards(f"/nl/onderwijs/{level}/programmas")}
    out = []
    for level in ("bachelor", "master"):
        found = list(cards(f"/education/{level}/programmes"))
        pages = get_all((UM + href for href, *_ in found if "/post-master/" not in href), 4)
        for href, title, meta in found:
            soup = parse(pages[UM + href] if UM + href in pages else get(UM + href, follow=False))
            text = clean(soup.main.get_text(" ")) if soup.main else ""
            name, degree, kind = maastricht_name(title)
            if "/research-master/" in href:
                kind = "research"
            elif "/post-master/" in href:
                kind = "advanced"
            degree, long = degree or maastricht_degree(text, name, level), years(meta)
            for page in ("", "/courses-and-curriculum", "/why-this-programme", "/your-future") if text and level == "bachelor" else ():
                if degree and long:
                    break
                more = parse(get(UM + href + page)).main
                more = clean(more.get_text(" ")) if more else ""
                degree = degree or maastricht_degree(more, name, level)
                long = long or next(filter(None, (years(m) for m in UM_LENGTH.findall(more))), [])
            twin = soup.select_one("link[rel=alternate][hreflang=nl]")
            out.append(study(
                name, UM + href, level, degree=degree, kind=kind,
                alt=other_name(name, name, dutch.get(twin["href"], "") if twin else ""),
                languages=languages(meta), english="en" in languages(meta), cities=cities(first(facts(soup), "location", "locatie")),
                years=long, fixus=FIXUS["maastricht"].get(href.rsplit("/", 1)[1], False)))
    return out


# --- run ------------------------------------------------------------------------------------------------------------
UNIVERSITIES = {"leiden": leiden, "uva": uva, "erasmus": erasmus, "utrecht": utrecht, "groningen": groningen,
                "maastricht": maastricht}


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
