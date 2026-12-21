"""Check the current dissertation after quarto render. Requires beautifulsoup4."""
from collections import Counter
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup


output = Path(__file__).resolve().parents[1] / "_book"

def check_edition(root, lang):
    pages = {p.name: BeautifulSoup(p.read_text(), "html.parser") for p in root.glob("*.html")}
    ids = {name: {node["id"] for node in doc.select("[id]")} for name, doc in pages.items()}
    refs = {ref["id"]: ref.select_one(".csl-left-margin").get_text(strip=True)
            for ref in pages["references.html"].select(".csl-entry")}
    assert set(refs.values()) == {f"[{i}]" for i in range(1, 175)}
    cited = set()
    counts = Counter()
    for name, doc in pages.items():
        assert doc.select_one(".thesis-tools .quarto-color-scheme-toggle"), name
        assert doc.html["lang"] == lang
        alternate = doc.select_one(".edition-picker a")
        assert alternate["href"] == ("../" if lang == "ru" else "ru/") + name
        assert alternate["hreflang"] == ("en" if lang == "ru" else "ru")
        assert doc.select_one(".edition-picker [aria-current]")["lang"] == lang
        assert doc.select_one(".thesis-brand").get_text() == "PhD Thesis by Grigory Uskov"
        assert doc.select_one('.thesis-tools a[href="https://github.com/uskovgs/Dissertation"]')
        assert doc.select_one('.thesis-tools a[download]')["href"].endswith("latex_src/dissertation.pdf")
        assert doc.select_one(".quarto-title > h1 + a.pdf-page"), name
        themes = doc.select("link.quarto-color-scheme[data-mode]")
        assert {theme["data-mode"] for theme in themes} == {"light", "dark"}, name
        for theme in themes:
            assert "font-family:Georgia" in (root / theme["href"]).read_text(), name
        for el in doc.select("a[href], img[src], script[src], link[href]"):
            target = urlsplit(el.get("href") or el.get("src") or "")
            if target.scheme or target.netloc:
                continue
            path = unquote(target.path).removeprefix("./") or name
            assert (root / path).exists(), (name, path)
            if target.fragment:
                if path.endswith(".pdf"):
                    assert re.fullmatch(r"page=[1-9]\d*", target.fragment), (name, target)
                    continue
                anchor = unquote(target.fragment)
                assert anchor in ids[path], (name, path, anchor)
                if el.get("role") == "doc-biblioref":
                    assert el.get_text(strip=True) == refs[anchor], (name, anchor)
                    cited.add(anchor)
        for selector in ('img[src*="figures/"]', "figure.quarto-float-fig", "figure.quarto-float-tbl",
                         "a.quarto-xref", "math", "a[role=doc-noteref]"):
            counts[selector] += len(doc.main.select(selector))
        assert not doc.select("merror")
        for annotation in doc.select("annotation"):
            annotation.decompose()
        raw = re.search(r"\\[a-zA-Z]|\$|\?\?|\[-?@|@\{", doc.main.get_text())
        assert not raw, (name, raw)

    assert cited == set(refs)
    pdf = Path("latex_src/dissertation.pdf")
    assert (output / pdf).read_bytes() == pdf.read_bytes()
    for chapter, page in zip(("introduction", "part1", "part2", "part3", "conclusion", "references", "appendix"),
                             (5, 21, 92, 138, 164, 165, 185)):
        href = pages[chapter + ".html"].main.select_one("a.pdf-page")["href"]
        assert href.endswith(f"{pdf}#page={page}"), (chapter, href)
    items = re.findall(r"\\bibitem\{([^}]+)\}", Path("latex_src/dissertation.bbl").read_text())
    assert [item.lower() for item in items] == [entry[4:].lower() for entry in refs]
    assert counts['img[src*="figures/"]'] == 168
    assert counts["figure.quarto-float-fig"] == 32
    assert counts["figure.quarto-float-tbl"] == 21
    assert counts["a.quarto-xref"] == 127
    assert counts["a[role=doc-noteref]"] == 23
    front = pages["index.html"].main
    assert front.select_one('.author a[href="https://orcid.org/0000-0002-0274-1350"] img')
    assert front.select_one('.author a[href="https://github.com/uskovgs"]')
    assert front.select_one('.affiliation a[href="https://iki.cosmos.ru/en"]')
    assert len(front.select(".defense-people strong")) == 4
    assert front.find("a", href="mailto:dissovet@sai.msu.ru")
    assert front.find("a", href="https://dissovet.msu.ru/dissertation/3637")
    intro = pages["introduction.html"].main
    assert [len(lst.find_all("li", recursive=False)) for lst in intro.select("ol")] == [3, 5, 6, 8]
    assert "ARTSS1-5" in intro.get_text() and intro.find("em", string="ART-XC")
    assert intro.find("msub", string=None) and ("Выборка №1" if lang == "ru" else "Sample 1") in pages["part1.html"].table.get_text()
    print(f"Проверено страниц — {len(pages)}, источников — {len(refs)}")
    print(lang, dict(counts))
    return pages


ru = check_edition(output / "ru", "ru")
en = check_edition(output, "en")
assert en.keys() == ru.keys()


def table_numbers(doc):
    return [re.findall(r"\d+(?:\.\d+)?", t.get_text(" ")) for t in doc.main.select("table")]


for name in ru:
    assert table_numbers(ru[name]) == table_numbers(en[name]), name
    for selector, attr in [("a.quarto-xref", "href"), ("[data-cites]", "data-cites")]:
        targets = [a[attr] for a in ru[name].select(selector)]
        if name == "part2.html" and attr == "href":
            # Photometry is in Table 2.5. The original points to the line list.
            if targets.count("#tbl-lines") == 2:
                targets[targets.index("#tbl-lines", targets.index("#tbl-lines") + 1)] = "#tbl-objects"
        assert targets == [a[attr] for a in en[name].select(selector)], (name, attr)
    assert [img["src"].removeprefix("../") for img in ru[name].main.select('img[src*="figures/"]')] == [
        img["src"] for img in en[name].main.select('img[src*="figures/"]')
    ], name
