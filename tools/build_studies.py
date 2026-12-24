#!/usr/bin/env python3
"""Writes the lists in data/studies/*.json into the study finder pages and the quiz pages (es, ca, en).

    python3 tools/build_studies.py           # update the pages
    python3 tools/build_studies.py --check   # exit 1 if any of them is out of date

Only the parts between <!-- studies:NAME --> and <!-- /studies:NAME --> are written; the rest of each page is edited by
hand. To add a university: add its list to data/studies (see fetch_studies.py), its name to UNIVERSITIES, its filter
button and its name in the texts to the three pages, and the link from its card on the universities pages.

The questions and areas of the quiz, and the points each answer gives to each area, are in data/quiz.json. An area lists its
bachelor's by name, so the same name at another university joins it by itself; the tests say which new names have no area.
"""
import json
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = {"es": "buscador-estudios.html", "ca": "ca-cercador-estudis.html", "en": "en-study-finder.html"}
QUIZ_PAGES = {"es": "test-que-estudiar-holanda.html", "ca": "ca-test-que-estudiar-holanda.html", "en": "en-quiz-what-to-study-netherlands.html"}
UNIVERSITIES = {"leiden": "Universiteit Leiden", "uva": "Universiteit van Amsterdam (UvA)", "erasmus": "Erasmus University Rotterdam",
                "utrecht": "Universiteit Utrecht", "groningen": "Rijksuniversiteit Groningen", "maastricht": "Maastricht University"}
# Cities with the same name in every language
CITIES = {"leiden": "Leiden", "delft": "Delft", "rotterdam": "Rotterdam", "utrecht": "Utrecht", "middelburg": "Middelburg",
          "groningen": "Groningen", "leeuwarden": "Leeuwarden", "maastricht": "Maastricht", "venlo": "Venlo", "heerlen": "Heerlen",
          "sittard": "Sittard-Geleen"}

TEXT = {
    "es": {
        "contact": "/#formulario", "ask": "Quiero estudiar esto", "or": "o", "year": ("año", "años"), "decimal": ",",
        "bachelor": "Bachelor", "master": "Máster", "research": "Máster de investigación", "advanced": "Máster avanzado",
        "fixus": "Plazas limitadas: solicitud hasta el 15 de enero",
        "fixus-en": "Plazas limitadas en la vía en inglés: solicitud hasta el 15 de enero",
        "cities": {**CITIES, "denhaag": "La Haya", "amsterdam": "Ámsterdam", "online": "En línea"},
        "languages": {"nl": "neerlandés", "en": "inglés", "de": "alemán", "fr": "francés", "it": "italiano", "es": "español",
                      "pt": "portugués", "ja": "japonés", "own": "el idioma que se estudia", "multi": "otros idiomas"},
        "months": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
        "date": "{d} de {m} de {y}", "any": "Todas las áreas",
        "step": "Pregunta {n} de {total}", "choose": {1: "Elige una.", 2: "Elige una o dos.", 3: "Elige hasta tres."},
        "count": ("{n} bachelor", "{n} bachelors"), "in-english": "{n} en inglés", "no-english": "ninguno en inglés",
        "fields": {
            "law": "Derecho y criminología", "economics": "Economía y empresa", "politics": "Política y relaciones internacionales",
            "psychology": "Psicología", "society": "Sociedad y comunicación", "languages": "Idiomas y culturas",
            "history": "Historia, filosofía y arqueología", "arts": "Arte, música y cine",
            "computing": "Informática, IA, matemáticas y datos", "science": "Ciencias y medio ambiente",
            "health": "Medicina y salud", "education": "Educación y pedagogía", "interdisciplinary": "Interdisciplinar"},
    },
    "ca": {
        "contact": "ca.html#formulari", "ask": "Vull estudiar això", "or": "o", "year": ("any", "anys"), "decimal": ",",
        "bachelor": "Bachelor", "master": "Màster", "research": "Màster de recerca", "advanced": "Màster avançat",
        "fixus": "Places limitades: sol·licitud fins al 15 de gener",
        "fixus-en": "Places limitades en la via en anglès: sol·licitud fins al 15 de gener",
        "cities": {**CITIES, "denhaag": "La Haia", "amsterdam": "Amsterdam", "online": "En línia"},
        "languages": {"nl": "neerlandès", "en": "anglès", "de": "alemany", "fr": "francès", "it": "italià", "es": "espanyol",
                      "pt": "portuguès", "ja": "japonès", "own": "la llengua que s'estudia", "multi": "altres llengües"},
        "months": "de gener,de febrer,de març,d'abril,de maig,de juny,de juliol,d'agost,de setembre,d'octubre,de novembre,de desembre".split(","),
        "date": "{d} {m} de {y}", "any": "Totes les àrees",
        "step": "Pregunta {n} de {total}", "choose": {1: "Tria'n una.", 2: "Tria'n una o dues.", 3: "Tria'n fins a tres."},
        "count": ("{n} bachelor", "{n} bachelors"), "in-english": "{n} en anglès", "no-english": "cap en anglès",
        "fields": {
            "law": "Dret i criminologia", "economics": "Economia i empresa", "politics": "Política i relacions internacionals",
            "psychology": "Psicologia", "society": "Societat i comunicació", "languages": "Llengües i cultures",
            "history": "Història, filosofia i arqueologia", "arts": "Art, música i cinema",
            "computing": "Informàtica, IA, matemàtiques i dades", "science": "Ciències i medi ambient",
            "health": "Medicina i salut", "education": "Educació i pedagogia", "interdisciplinary": "Interdisciplinari"},
    },
    "en": {
        "contact": "en.html#form", "ask": "I want to study this", "or": "or", "year": ("year", "years"), "decimal": ".",
        "bachelor": "Bachelor's", "master": "Master's", "research": "Research master's", "advanced": "Advanced master's",
        "fixus": "Limited places: apply by 15 January",
        "fixus-en": "Limited places in the English track: apply by 15 January",
        "cities": {**CITIES, "denhaag": "The Hague", "amsterdam": "Amsterdam", "online": "Online"},
        "languages": {"nl": "Dutch", "en": "English", "de": "German", "fr": "French", "it": "Italian", "es": "Spanish",
                      "pt": "Portuguese", "ja": "Japanese", "own": "the language studied", "multi": "other languages"},
        "months": "January February March April May June July August September October November December".split(),
        "date": "{d} {m} {y}", "any": "All fields",
        "step": "Question {n} of {total}", "choose": {1: "Choose one.", 2: "Choose one or two.", 3: "Choose up to three."},
        "count": ("{n} bachelor's", "{n} bachelor's"), "in-english": "{n} in English", "no-english": "none in English",
        "fields": {
            "law": "Law and criminology", "economics": "Economics and business", "politics": "Politics and international relations",
            "psychology": "Psychology", "society": "Society and communication", "languages": "Languages and cultures",
            "history": "History, philosophy and archaeology", "arts": "Art, music and film",
            "computing": "Computer science, AI, maths and data", "science": "Science and environment",
            "health": "Medicine and health", "education": "Education and child studies", "interdisciplinary": "Interdisciplinary"},
    },
}


def lists():
    return {key: json.loads((ROOT / f"data/studies/{key}.json").read_text(encoding="utf-8")) for key in UNIVERSITIES}


def length(years, lang):
    t = TEXT[lang]
    numbers = [str(y).replace(".", t["decimal"]) for y in years]
    return f"{f' {t['or']} '.join(numbers)} {t['year'][years != [1]]}" if years else ""


def spoken(study, lang):
    codes = study["languages"]
    choice = study.get("english") and "nl" in codes      # a Dutch track or an English one
    names = [TEXT[lang]["languages"][c] for c in (["nl", "en"] if choice else codes)]
    if not names:
        return ""
    joint = TEXT[lang]["or"] if choice else {"es": "y", "ca": "i", "en": "and"}[lang]
    if lang == "es" and joint == "y" and names[-1].startswith("i"):
        joint = "e"
    text = f"{', '.join(names[:-1])} {joint} {names[-1]}" if len(names) > 1 else names[0]
    return text[0].upper() + text[1:]


def row(study, university, lang):
    t = TEXT[lang]
    tokens = [study["level"], university] + ["en"] * bool(study.get("english")) + ["nl"] * ("nl" in study["languages"]) + study["fields"]
    level = t[study.get("kind") or study["level"]] + (f" ({study['degree']})" if study.get("degree") else "")
    cities = ", ".join(t["cities"][c] for c in study["cities"])
    facts = " · ".join(filter(None, (level, UNIVERSITIES[university], cities, length(study["years"], lang), spoken(study, lang))))
    fixus = study.get("fixus") and t["fixus-en" if study["fixus"] == "en" else "fixus"]
    return (
        f'<li data-s="{" ".join(tokens)}"><div><a href="{escape(study["url"])}" target="_blank" rel="noopener">{escape(study["name"])}</a>'
        + (f' <small>{escape(study["alt"])}</small>' if study.get("alt") else "")
        + f"<p>{escape(facts, quote=False)}</p>"
        + (f'<p class="study-fixus">{fixus}</p>' if fixus else "")
        + f'</div><a class="btn btn--ghost btn--sm study-ask" href="{t["contact"]}">{t["ask"]}</a></li>'
    )


def question(q, number, total, lang):
    t = TEXT[lang]
    kind = "radio" if q["max"] == 1 else "checkbox"
    options = []
    for n, option in enumerate(q["options"], 1):
        points = " ".join(f"{area}:{p}" for area, p in option.get("points", {}).items())
        data = (f' data-points="{points}"' if points else "") + (f' data-only="{option["only"]}"' if option.get("only") else "")
        name = f"{q['id']}-{n}"
        options.append(f'<input class="visually-hidden" type="{kind}" id="{name}" name="{q["id"]}"{data}>'
                       f'<label class="chip" for="{name}">{escape(option[lang], quote=False)}</label>')
    return (
        f'<div class="quiz-question faq" role="group" aria-labelledby="{q["id"]}" data-max="{q["max"]}"{" hidden" * (number > 1)}>\n'
        f'<div class="faq-aside"><p class="quiz-step">{t["step"].format(n=number, total=total)}</p>'
        f'<h2 id="{q["id"]}" tabindex="-1">{escape(q[lang], quote=False)}</h2><p>{t["choose"][q["max"]]}</p></div>\n'
        f'<div class="quiz-options">\n' + "\n".join(options) + "\n</div>\n</div>"
    )


def area(key, info, bachelors, lang):
    """bachelors: [(study, university)]. Those in English go first, then in the order of the area's own list."""
    t = TEXT[lang]
    order = {name.lower(): n for n, name in enumerate(info["studies"])}
    found = [b for b in bachelors if b[0]["name"].lower() in order]
    found.sort(key=lambda b: (not b[0].get("english"), order[b[0]["name"].lower()], list(UNIVERSITIES).index(b[1])))
    english = sum(bool(s.get("english")) for s, _ in found)
    count = t["count"][len(found) != 1].format(n=len(found)) + ", " + (t["in-english"].format(n=english) if english else t["no-english"])
    name, description = info[lang]
    return (
        f'<details data-area="{key}"><summary><span>{escape(name, quote=False)} <small>{count}</small></span></summary><div class="faq-answer">'
        f'<p>{escape(description, quote=False)}</p>\n<ul class="study-list">\n' + "\n".join(row(s, u, lang) for s, u in found) + "\n</ul></div></details>"
    )


def fill(page, parts):
    text = (ROOT / page).read_text(encoding="utf-8")
    for name, part in parts.items():
        text, found = re.subn(rf"(<!-- studies:{name} -->).*?(<!-- /studies:{name} -->)", lambda k: k[1] + part + k[2], text, flags=re.S)
        assert found, f"{page} has no studies:{name}"
    return text


def render():
    data = lists()
    quiz = json.loads((ROOT / "data/quiz.json").read_text(encoding="utf-8"))
    studies = [(s, key) for key, d in data.items() for s in d["studies"]]
    studies.sort(key=lambda x: (x[0]["level"], x[0]["name"].lower(), list(UNIVERSITIES).index(x[1])))
    left_out = {name.lower() for name in quiz["left out"]}
    bachelors = [(s, key) for s, key in studies if s["level"] == "bachelor" and s["name"].lower() not in left_out]
    y, m, d = min(d["checked"] for d in data.values()).split("-")
    out = {}
    for lang in PAGES:
        t = TEXT[lang]
        date = t["date"].format(d=int(d), m=t["months"][int(m) - 1], y=y)
        labels = sorted(t["fields"].items(), key=lambda f: (f[0] == "interdisciplinary", f[1]))
        out[ROOT / PAGES[lang]] = fill(PAGES[lang], {
            "universities": str(len(UNIVERSITIES)),
            "date": date,
            "list": "\n" + "\n".join(row(s, key, lang) for s, key in studies) + "\n",
            "total": str(len(studies)),
            "english": str(sum(bool(s.get("english")) for s, _ in studies)),
            "fields": "\n" + "\n".join([f'<option value="">{t["any"]}</option>'] + [f'<option value="{k}">{v}</option>' for k, v in labels]) + "\n",
        })
        areas = sorted(quiz["areas"], key=lambda key: (key == "broad", quiz["areas"][key][lang][0]))
        out[ROOT / QUIZ_PAGES[lang]] = fill(QUIZ_PAGES[lang], {
            "date": date,
            "questions": "\n" + "\n".join(question(q, n, len(quiz["questions"]), lang) for n, q in enumerate(quiz["questions"], 1)) + "\n",
            "areas": "\n" + "\n".join(area(key, quiz["areas"][key], bachelors, lang) for key in areas) + "\n",
            "bachelors": str(len(bachelors)),
            "bachelors-english": str(sum(bool(s.get("english")) for s, _ in bachelors)),
            "area-count": str(len(areas)),
        })
    return out


def main():
    stale = {page: text for page, text in render().items() if page.read_text(encoding="utf-8") != text}
    if "--check" in sys.argv:
        print("\n".join(f"out of date: {page.name}" for page in stale) or "up to date")
        sys.exit(bool(stale))
    for page, text in stale.items():
        page.write_text(text, encoding="utf-8")
    print(f"{len(stale)} pages updated; now run python3 tools/build_llm.py")


if __name__ == "__main__":
    main()
