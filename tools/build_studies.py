#!/usr/bin/env python3
"""Writes the lists in data/studies/*.json into the study finder pages (es, ca, en).

    python3 tools/build_studies.py           # update the pages
    python3 tools/build_studies.py --check   # exit 1 if any of them is out of date

Only the parts between <!-- studies:NAME --> and <!-- /studies:NAME --> are written; the rest of each page is edited by
hand. To add a university: add its list to data/studies (see fetch_studies.py), its name to UNIVERSITIES, its filter
button and its name in the texts to the three pages, and the link from its card on the universities pages.
"""
import json
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = {"es": "buscador-estudios.html", "ca": "ca-cercador-estudis.html", "en": "en-study-finder.html"}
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


def render():
    data = lists()
    studies = [(s, key) for key, d in data.items() for s in d["studies"]]
    studies.sort(key=lambda x: (x[0]["level"], x[0]["name"].lower(), list(UNIVERSITIES).index(x[1])))
    y, m, d = min(d["checked"] for d in data.values()).split("-")
    out = {}
    for lang, page in PAGES.items():
        t = TEXT[lang]
        labels = sorted(t["fields"].items(), key=lambda f: (f[0] == "interdisciplinary", f[1]))
        parts = {
            "list": "\n" + "\n".join(row(s, key, lang) for s, key in studies) + "\n",
            "total": str(len(studies)),
            "universities": str(len(UNIVERSITIES)),
            "english": str(sum(bool(s.get("english")) for s, _ in studies)),
            "date": t["date"].format(d=int(d), m=t["months"][int(m) - 1], y=y),
            "fields": "\n" + "\n".join([f'<option value="">{t["any"]}</option>'] + [f'<option value="{k}">{v}</option>' for k, v in labels]) + "\n",
        }
        text = (ROOT / page).read_text(encoding="utf-8")
        for name, part in parts.items():
            text, found = re.subn(rf"(<!-- studies:{name} -->).*?(<!-- /studies:{name} -->)", lambda k: k[1] + part + k[2], text, flags=re.S)
            assert found, f"{page} has no studies:{name}"
        out[ROOT / page] = text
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
