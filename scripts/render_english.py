"""Build the English Quarto project using the same assets as the Russian book."""
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
output = root / os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", "_book")


def decorate(page, lang):
    text = page.read_text()
    if 'class="thesis-tools"' in text:
        return
    en = lang == "en"
    prefix = "" if en else "../"
    other = "ru" if en else "en"
    href = ("ru/" if en else "../") + page.name
    if not en:
        text = re.sub(r'((?:href|src)=")(?:\./)?(figures/|latex_src/)', r'\1../\2', text)
    theme = re.search(r'<a [^>]*class="quarto-color-scheme-toggle[^>]*>.*?</a>', text)[0]
    text = text.replace(theme, "", 1)
    editions = []
    for code, label in [("en", "English"), ("ru", "Русский")]:
        attrs = f'lang="{code}" title="{label}" aria-label="{label}"'
        if lang == code:
            editions.append(f'<span {attrs} aria-current="true">{code.upper()}</span>')
        else:
            editions.append(f'<a {attrs} hreflang="{code}" href="{href}">{code.upper()}</a>')
    toolbar = (root / "common/toolbar.html").read_text().format(
        navigation="Thesis tools" if en else "Панель диссертации",
        language="Language" if en else "Язык", editions="".join(editions),
        download="Download thesis in Russian (PDF)" if en else "Скачать диссертацию в PDF",
        pdf=prefix + "latex_src/dissertation.pdf", theme=theme,
        github="Source on GitHub" if en else "Исходники на GitHub")
    nav = '<nav class="quarto-secondary-nav">'
    text = text.replace(nav, toolbar + nav, 1)
    text = text.replace("</head>", f'<link rel="alternate" hreflang="{other}" href="{href}">\n</head>', 1)
    text = text.replace('href="./"', 'href="./index.html"')
    for field, url in [("author", "https://github.com/uskovgs"),
                       ("affiliation", "https://iki.cosmos.ru/en")]:
        text = re.sub(f'(<p class="{field}">)([^<]+)',
                      lambda m: f'{m[1]}<a href="{url}">{m[2].strip()}</a> ', text, count=1)
    pdf = re.search(r'<p>(<a [^>]*class="pdf-page"[^>]*>.*?</a>)</p>', text)
    if pdf:
        text = text.replace(pdf[0], "", 1)
        link = pdf[1].replace('rel="noopener">', 'rel="noopener"><i class="bi bi-file-earmark-pdf" aria-hidden="true"></i> ')
        text = text.replace("</h1>", "</h1>\n" + link, 1)
    page.write_text(text)


def stage_russian():
    # Keep Russian chapters separate before placing the English edition at the root.
    ru = output / "ru"
    ru.mkdir(exist_ok=True)
    for page in output.glob("*.html"):
        if 'lang="ru"' in page.read_text()[:250]:
            page.replace(ru / page.name)
    shutil.copytree(output / "site_libs", ru / "site_libs", dirs_exist_ok=True)
    for name in ("styles.css", "search.json"):
        if (output / name).exists():
            shutil.copy2(output / name, ru / name)
    env = dict(os.environ, QUARTO_PROJECT_OUTPUT_DIR=str(ru))
    subprocess.run(["python3", "scripts/book_references.py"], check=True, env=env)
    for page in ru.glob("*.html"):
        decorate(page, "ru")


def build():
    # Keep Quarto caches, paths and source files independent between languages.
    with TemporaryDirectory(prefix="quarto-english-") as directory:
        project = Path(directory)
        for source in [*root.glob("en/*.qmd"), root / "en/_quarto.yml"]:
            shutil.copy2(source, project / source.name)
        for path in ["styles.css", "common/litera-dark.scss", "common/theme.html",
                     "common/galleries.html", "filters/latex.lua", "csl/ieee.csl",
                     "references-fixed.bib", "scripts/book_references.py",
                     "latex_src/dissertation.pdf"]:
            (project / path).parent.mkdir(exist_ok=True)
            shutil.copy2(root / path, project / path)
        for source in root.glob("en/common/*.qmd"):
            shutil.copy2(source, project / "common" / source.name)
        shutil.copytree(root / "figures", project / "figures")
        env = {k: v for k, v in os.environ.items() if not k.startswith("QUARTO_PROJECT_")}
        subprocess.run(["quarto", "render"], cwd=project, check=True, env=env)
        built = project / "_book"
        for page in built.glob("*.html"):
            decorate(page, "en")
        shutil.copytree(built, output, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("figures", "latex_src"))


if __name__ == "__main__":
    if any('lang="ru"' in page.read_text()[:250] for page in output.glob("*.html")):
        stage_russian()
    build()
