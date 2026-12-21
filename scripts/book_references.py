"""Use the chapter citeproc entries for a single numbered list in the HTML book."""
import os
import re
import json
from pathlib import Path

out = Path(os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", "_book"))
# The sidebar orders the chapters, including the appendix.
config = Path("_quarto.yml").read_text()
pages = [out / (name + ".html") for name in re.findall(r"^    - (?:href: )?([\w-]+)\.qmd$", config, re.M)
         if name != "references"]
refs = out / "references.html"

# Quarto runs citeproc separately for each chapter. Keep the hidden references
# in place for citation previews and reuse their Russian formatting.
entry = re.compile(r'<div id="ref-([^"]+)" class="csl-entry"[^>]*>.*?</div>\s*</div>', re.S)
label = re.compile(r'(<div class="csl-left-margin">)\[\d+\]')
link = re.compile(r'(<a href="references\.html#ref-([^"]+)" role="doc-biblioref">)\[\d+\]')
entries = {}
numbers = {}


def number_entry(m):
    key = m[1]
    number = numbers.setdefault(key, len(numbers) + 1)
    result, count = label.subn(lambda x: x[1] + f"[{number}]", m[0])
    if count != 1:
        raise ValueError(f"Не найден номер публикации {key}")
    entries[key] = result
    return result


def update():
    if not refs.exists() or not all(p.exists() for p in pages):
        return  # Single-chapter preview before the first full render.
    for page in pages:
        original = page.read_text()
        html = entry.sub(number_entry, original)
        html = link.sub(lambda m: m[1] + f"[{numbers[m[2]]}]", html)
        if html != original:
            page.write_text(html)
    html = refs.read_text()
    old = list(entry.finditer(html))
    if not old or not entries:
        raise ValueError("Не найден список литературы IEEE")
    bibliography = "\n".join(entries.values())
    refs.write_text(html[:old[0].start()] + bibliography + html[old[-1].end():])
    search = out / "search.json"
    if search.exists():
        index = json.loads(search.read_text())
        for item in index:
            if item["href"] == refs.name:
                item["text"] = re.sub("<[^>]+>", "", bibliography)
        search.write_text(json.dumps(index, ensure_ascii=False))
    print(f"Публикаций в общем списке литературы: {len(entries)}")


if __name__ == "__main__":
    update()
