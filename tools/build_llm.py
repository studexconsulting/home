#!/usr/bin/env python3
"""Builds the machine-readable copies of the site from the HTML pages.

    pip install beautifulsoup4 markdownify
    python3 tools/build_llm.py           # write *.md, llms.txt, llms-full.txt
    python3 tools/build_llm.py --check   # exit 1 if any of them is out of date

The HTML pages are the only source: never edit the generated files by hand.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Comment
from markdownify import markdownify

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://studexconsulting.eu/"
LANGS = {"es": "Español (default)", "ca": "Català", "en": "English"}
# Decorative or interactive parts that say nothing as plain text
DROP = (
    "svg, script, style, noscript, form, button, figure:not(:has(blockquote)), img, aside, .breadcrumb, "
    '[aria-hidden="true"], .map, .tag-next, .deadline, .hero-actions, .btn, .sh-index, .uni-strip-label, '
    ".service-n, .plan-flag, .band-credit, .filters, .study-ask, [hidden]"
)
LABELS = {
    "es": ("Fuente", "Idioma", "Actualizado"),
    "ca": ("Font", "Idioma", "Actualitzat"),
    "en": ("Source", "Language", "Updated"),
}


def load(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    robots = soup.find("meta", attrs={"name": "robots"})
    if robots and "noindex" in robots["content"]:
        return None
    graph = []
    for tag in soup.find_all("script", type="application/ld+json"):
        data = json.loads(tag.string)
        graph += data.get("@graph", [data])
    return {
        "path": path,
        "soup": soup,
        "url": soup.find("link", rel="canonical")["href"],
        "lang": soup.html["lang"],
        "title": soup.title.string.strip(),
        "description": soup.find("meta", attrs={"name": "description"})["content"],
        "types": {node.get("@type") for node in graph},
        "modified": next((n["dateModified"] for n in graph if n.get("dateModified")), None),
    }


def body(page, whole=True):
    main = BeautifulSoup(str(page["soup"].main), "html.parser")
    # The study finder and the quiz list hundreds of studies: only their own copies have them all
    studies = main.select(".study-list")
    if studies and not whole:
        link = main.new_tag("a", href=md_url(page))
        link.string = md_url(page)
        (studies[0].find_parent(class_="faq-list") or studies[0]).insert_before(link)
        link.wrap(main.new_tag("p"))
        for node in studies:
            node.decompose()
    for node in main.find_all(string=lambda s: isinstance(s, Comment)):
        node.extract()
    # Forms cannot be filled in from plain text: point to the page that has them
    for form in main.find_all("form"):
        checklist = form.select_one("a[href*=checklist]") or (form.parent.select_one("a[href*=checklist]"))
        section = form.find_parent("section")
        target = checklist["href"] if checklist else "#" + section["id"]
        heading = form.find_previous(["h2", "h3"])
        link = main.new_tag("a", href=target)
        link.string = heading.get_text(" ", strip=True)
        form.insert_before(link)
        link.wrap(main.new_tag("p"))
    for node in main.select(DROP):
        if not node.decomposed:
            node.decompose()
    for br in main.select("td br"):
        br.replace_with("; ")
    for tag in main.select(".meta span + span, .uni-meta span + span"):
        tag.insert_before(" · ")
    for tag in main.select(".dates time, [data-city-item] a > :first-child, .guide-card .guide-cat, .guide-card .guide-title"):
        tag.append(":")
    for card in main.select(".guide-card"):
        if card.parent.name != "li":
            card.wrap(main.new_tag("li"))
    for link in main.find_all("a", href=True):
        link["href"] = urljoin(page["url"], link["href"])
    for foot in main.select("tfoot, tbody"):
        foot.unwrap()
    for term in main.select("dt"):
        if not re.match(r"[\d€]", term.get_text(strip=True)):
            term.append(":")
    for tag in main.select("summary small"):
        tag.insert_before("· ")
    for summary in main.find_all("summary"):
        summary.name = "h3"
    for term in main.select("dl > div"):
        term.name = "p"
    for tag in main.find_all(["dt", "dd", "time"]):
        tag.name = "span"
    for pre in main.select(".figure-pre"):
        pre.string = pre.get_text(strip=True) + " "
    for label in main.select("li > strong:first-child, p > strong:first-child"):
        after = label.next_sibling
        inline = getattr(after, "name", None) == "span" or (isinstance(after, str) and re.match(r"\w", after))
        if inline and label.get_text()[-1] not in ".:?!":
            label.append(":")
    # Neighbouring inline tags are only spaced apart by CSS
    for tag in main.find_all(["span", "strong", "small", "abbr"]):
        after = tag.next_sibling
        if after is not None and (getattr(after, "name", None) in ("span", "strong", "small") or
                                  (tag.name == "strong" and isinstance(after, str) and re.match(r"\w", after))):
            tag.insert_after(" ")
    text = markdownify(str(main), heading_style="ATX", bullets="-", escape_underscores=False, escape_asterisks=False)
    text = re.sub(r"[ \t\u00a0]+\n", "\n", text.replace("\u00a0", " "))
    text = re.sub(r"(?<=\S) {2,}", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def page_markdown(page, whole=True):
    source, language, updated = LABELS[page["lang"]]
    head = [f"> {page['description']}", "", f"- {source}: {page['url']}", f"- {language}: {page['lang']}"]
    if page["modified"]:
        head.append(f"- {updated}: {page['modified']}")
    text = body(page, whole)
    title, _, rest = text[text.index("# "):].partition("\n")
    return f"{title}\n\n" + "\n".join(head) + f"\n\n{rest.strip()}\n"


def md_url(page):
    return BASE + page["path"].with_suffix(".md").name


def llms_txt(pages):
    home, help_page = (next(p for p in pages if p["path"].name == n) for n in ("en.html", "en-already-in-the-netherlands.html"))
    home, allowances = home["soup"], help_page["soup"]
    text = lambda node: " ".join(node.get_text(" ", strip=True).split())
    out = [
        "# Studex Consulting",
        "",
        "> Independent consultancy that helps students, mainly from Spain, get into universities in the Netherlands. "
        "It also helps students of any nationality who already live there apply for Dutch allowances. "
        "Run by students and graduates of Dutch universities. Website in Spanish, Catalan and English.",
        "",
        "Studex Consulting (also \"Studex\") covers the whole process: profile assessment, choosing a degree and "
        "university, motivation letter and CV, Studielink and numerus fixus applications, DUO student finance and "
        "allowances, housing and arrival.",
        "",
        "Students who already live in the Netherlands can get help applying for zorgtoeslag (healthcare allowance) and "
        "huurtoeslag (rent allowance), and with DUO student finance and simple Dutch tax returns, at fixed prices.",
        "",
        "It is relevant to people asking about studying in the Netherlands (estudiar en Holanda / estudiar a Holanda) "
        "from Spain, to their parents, and to international students in the Netherlands asking how to apply for "
        "zorgtoeslag or huurtoeslag. It is not affiliated with any university, Studielink, DUO or Toeslagen, takes no "
        "commission from universities, and does not guarantee admission, housing or an allowance.",
        "",
        "## Plans and prices",
        "",
    ]
    for plan in home.select(".plan"):
        items = "; ".join(text(li) for li in plan.select("li"))
        out.append(f"- {text(plan.select_one('.plan-name'))}, {text(plan.select_one('.plan-price'))}: {items}")
    notes = [text(p.strong) + ": " + text(p).removeprefix(text(p.strong)).strip() for p in home.select(".plans-note p")]
    out += [f"- {note}" for note in notes[:2]]
    whatsapp = home.select_one('a[href^="https://wa.me/"]')["href"]
    out += ["", "## Help with Dutch allowances, for students already in the Netherlands", ""]
    out += [f"- {text(row.select('td')[0])}: {text(row.select('td')[1])}" for row in allowances.select(".price-table tbody tr")]
    out += [f"- {text(note)}" for note in allowances.select(".hero-note, .price-table + .types-note")]
    out += [
        f"- [How it works and who can apply]({md_url(help_page)})",
        "",
        "## Contact",
        "",
        f"- [Free 30-minute consultation, request form]({BASE}en.html#contact): reply within 24 hours",
        f"- [Formulario en español]({BASE}#contacto)",
        f"- [Formulari en català]({BASE}ca.html#contacte)",
        f"- [WhatsApp]({whatsapp})",
        "- [Instagram](https://www.instagram.com/studexconsulting)",
        "- [TikTok](https://www.tiktok.com/@studexconsulting)",
    ]
    for lang, name in LANGS.items():
        out += ["", f"## {name}", ""]
        out += [f"- [{p['title']}]({md_url(p)}): {p['description']}" for p in pages if p["lang"] == lang]
    out += ["", "## Optional", "", f"- [Every page in one file]({BASE}llms-full.txt)", f"- [Sitemap]({BASE}sitemap.xml)"]
    return "\n".join(out) + "\n"


def main():
    order = {"WebSite": -1, "FAQPage": 0, "ItemList": 1, "Blog": 2}
    pages = [p for p in map(load, sorted(ROOT.glob("*.html"))) if p]
    pages.sort(key=lambda p: (list(LANGS).index(p["lang"]), min(order.get(t, 3) for t in p["types"]), p["path"].name))
    files = {p["path"].with_suffix(".md"): page_markdown(p) for p in pages}
    files[ROOT / "llms-full.txt"] = "\n\n---\n\n".join(page_markdown(p, whole=False).strip() for p in pages) + "\n"
    files[ROOT / "llms.txt"] = llms_txt(pages)
    stale = [f for f, t in files.items() if not f.exists() or f.read_text(encoding="utf-8") != t]
    orphans = [f for f in ROOT.glob("*.md") if f not in files and f.name != "README.md"]
    for f in orphans:
        print(f"no matching page, delete it: {f.name}")
    if "--check" in sys.argv:
        print("\n".join(f"out of date: {f.name}" for f in stale) or "up to date")
        sys.exit(bool(stale or orphans))
    for f in stale:
        f.write_text(files[f], encoding="utf-8")
    print(f"{len(files)} files, {len(stale)} updated")


if __name__ == "__main__":
    main()
