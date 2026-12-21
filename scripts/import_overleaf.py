"""One-way import of this dissertation. Quarto renders the resulting qmd directly."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "latex_src"
IMAGE = re.compile(r"\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}")


def read_tex(name):
    return re.sub(r"(?<!\\)%.*", "", (SRC / (name + ".tex")).read_text())


def image_path(name):
    dest = Path("figures") / Path(name).relative_to("images")
    if Path(name).suffix in (".pdf", ".eps"):
        return dest.with_suffix(".png")
    return dest


def convert_image(name, refresh=False):
    src, dest = SRC / name, ROOT / image_path(name)
    if not refresh and dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix not in (".pdf", ".eps"):
        shutil.copy2(src, dest)
        return
    crop = "-dEPSCrop" if src.suffix == ".eps" else "-dUseCropBox"
    png = subprocess.check_output([
        "gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", crop, "-sDEVICE=png16m",
        "-dTextAlphaBits=4", "-dGraphicsAlphaBits=4", "-r180", "-sOutputFile=-", str(src)
    ])
    subprocess.run(["magick", "png:-", *(["-rotate", "90"] if src.suffix == ".eps" else []), "-resize", "1800x1800>", "-strip", str(dest)],
                   input=png, check=True)


def figures(refresh=False):
    names = {name for n in range(1, 4)
             for name in IMAGE.findall(read_tex(f"Dissertation/part{n}"))}
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda name: convert_image(name, refresh), sorted(names)))
    print(f"Готово изображений: {len(names)}")

LABEL = re.compile(r"\\label\{([^}]+)\}")
INCLUDE = "{{< include common/preamble.qmd >}}"
KEYS = {k.lower(): k for k in re.findall(r"@\w+\s*\{\s*([^,]+),", (ROOT / "references.bib").read_text())}


def key(label):
    if label == "chart:bpt":
        return "fig-classification-bpt"
    if label == "tab:xray_params":
        return "tbl-sample-xray-params"
    if label == "tab:xray-obs":  # Two labels for the same table.
        label = "tab:obs"
    kind, name = label.split(":")
    prefix = {"fig": "fig", "chart": "fig", "tab": "tbl", "eq": "eq"}.get(kind, "sec")
    return prefix + "-" + re.sub(r"[/_]", "-", name.lower())


def argument(text, start):
    """Read one braced argument, including any nested TeX groups."""
    assert text[start] == "{"
    depth = 1
    for i in range(start + 1, len(text)):
        if text[i-1] != "\\":
            depth += (text[i] == "{") - (text[i] == "}")
        if depth == 0:
            return text[start+1:i], i + 1
    raise ValueError(text[start:start+80])


def replace_args(text, pattern, repl):
    out = []
    pos = 0
    while match := re.search(pattern + r"(?=\{)", text[pos:]):
        out.append(text[pos:pos+match.start()])
        value, pos = argument(text, pos + match.end())
        out.append(repl(value))
    return "".join(out) + text[pos:]


def inline(text):
    text = text.replace(r"\protect", "").replace(r"\n2ha", r"\niiha").replace(r"\o3hb", r"\oiiihb")
    text = text.replace(r"\'{о}", "о́")
    text = re.sub(r"\\\[(.*?)\\\]", r"$$\1$$\n", text, flags=re.S)
    text = text.replace(r"\,", " ").replace(r"\ ", " ").replace("~", " ")
    text = text.replace("<<", "«").replace(">>", "»")
    text = text.replace("''", "»").replace(chr(96)*2, "«")
    text = re.sub(chr(96) + r"([^'\n]+?)['\x60]", r"«\1»", text)
    text = text.replace(r"{}[", "[").replace(r"\AA", "Å")
    text = re.sub(r"\\ref\{([^}]+)\}", lambda m: "[-@" + key(m[1]) + "]", text)
    text = re.sub(r"\\cite\{([^}]+)\}", lambda m: "[" + "; ".join(
        "@{" + KEYS[k.strip().lower()] + "}" if ".." in k else "@" + KEYS[k.strip().lower()]
        for k in m[1].split(",")) + "]", text)
    text = replace_args(text, r"\\url", lambda url: "<" + url + ">")
    text = replace_args(text, r"\\footnote", footnote)
    # Keep TeX math delimiters valid before a digit, e.g. [OIII]$\lambda$5007.
    def math(m):
        expr = m[1].strip()
        return "$" + expr + "$" + ("\u200b" if text[m.end():m.end()+1].isdigit() else "")
    return re.sub(r"\$([^$]*)\$", math, text)


def footnote(note):
    note = note.strip()
    if re.fullmatch(r"(?:https?://|www\.|erosita\.mpe\.)\S+", note):
        url = note.replace(r"\_", "_")
        note = "<" + (url if "://" in url else "https://" + url) + ">"
    return "^[" + note + "]"


def prose(text):
    text = re.sub(r"\\(?:begin|end)\{landscape\}|\\(?:small|normalsize|begingroup|endgroup|centering|FloatBarrier)\b", "", text)
    text = re.sub(r"\\renewcommand\{\\arraystretch\}\{[^}]+\}", "", text)
    text = re.sub(r"\\addtocounter\{\w+\}\{-1\}", "", text)
    text = re.sub(r"\\(?:begin|end)\{itemize\}", "\n\n", text)
    text = re.sub(r"\\item\s+", "\n- ", text)
    text = text.replace(r"\begin{flushleft}", "\n::: {.notes}\n\n").replace(r"\end{flushleft}", "\n\n:::\n")
    text = re.sub(r"\\(chapter|section|subsection|subsubsection)\{([^{}]+)\}(?:\s*\\label\{([^}]+)\})?",
                  heading, text)
    return inline("\n".join(line.strip() for line in text.splitlines()))


def heading(m):
    level = ("chapter", "section", "subsection", "subsubsection").index(m[1]) + 1
    title = " ".join(m[2].split()).replace(r"\art", "ART-XC").replace(r"\srg", "СРГ").replace(r"\ero", "eROSITA")
    ident = " {#" + key(m[3]) + "}" if m[3] else ""
    return "\n\n" + "#" * level + " " + title + ident + "\n\n"


def caption(block):
    text = LABEL.sub("", block)
    start = re.search(r"\\caption(?:\[\])?\s*", text).end()
    return inline(" ".join(argument(text, start)[0].split()))


def figure(group):
    ident = key(LABEL.search(group[0])[1])
    names = [name for block in group for name in IMAGE.findall(block)]
    # Use the printed object identifiers, which can differ from the file names.
    labels = re.findall(r"^\s*SRGA\\,J([\d.+$!\\-]+)", "\n".join(group), re.M)
    if labels:
        assert ident in ("fig-opt-spec", "fig-xray-plots")
    cols = {"fig-guid-images": 3, "fig-guid-images-6df": 2, "fig-opt-spec": 1,
            "fig-xray-plots": 2}.get(ident, len(names))
    images = []
    for i, name in enumerate(names):
        alt = Path(name).stem
        if i < len(labels):
            alt = "SRGA J" + labels[i].replace(r"\!", "").replace("$", "").rstrip("\\")
        images.append(f"![]({image_path(name)})" + '{fig-alt="' + alt
                      + '" group="' + ident + '" loading="lazy"}')
    captions = [caption(group[0])]
    for block in group[1:]:
        note = re.sub(r"^Продолжение\.?\s*", "", caption(block))
        if note:
            captions.append(note)
    return (f'::: {{#{ident} layout-ncol="{cols}"}}\n\n' + "\n\n".join(images)
            + "\n\n" + " ".join(captions) + "\n:::")


def table(block):
    title = caption(block)
    label = LABEL.search(block)
    if "longtable" in block:
        # Keep a single header. Print-only continuation headers/footers repeat it.
        head = block.split(r"\toprule", 1)[1].split(r"\endfirsthead")[0]
        body = block.split(r"\endlastfoot")[1].split(r"\end{longtable}")[0]
        cols = "l" + "c" * head.split(r"\\")[0].count("&")
        data = "\\toprule\n" + head.strip() + "\n" + body.strip()
    else:
        cols, data = re.search(r"\\begin\{tabular\}(?:\[t\])?\{([^}]+)\}(.*?)\\end\{tabular\}", block, re.S).groups()
    data = replace_args(data, r"\\makecell", lambda s: s.replace(r"\\", " "))
    data = re.sub(r"\\(?:addlinespace(?:\[[^]]*\])?|cmidrule\(lr\)\{.*?\}|hspace\{.*?\})", "", data)
    data = data.replace(r"\newline", r"\quad ")
    rows = data.splitlines()
    for i, line in enumerate(rows):
        if m := re.search(r"\\multirow\[t\]\{-(\d+)\}\{\*\}\{\\raggedright\\arraybackslash (.*?)\}", line):
            rows[i] = line.replace(m[0], "")
            for j in range(i - int(m[1]) + 1, i + 1):
                assert rows[j].lstrip().startswith("&")
                rows[j] = m[2] + " " + rows[j]
    data = "\n".join(line.strip() for line in rows if line.strip())
    fence = chr(96)*3
    tab = fence + "{=latex}\n\\begin{tabular}{" + cols + "}\n" + data + "\n\\end{tabular}\n" + fence
    if label:
        out = "::: {#" + key(label[1]) + "}\n\n" + tab + "\n\n" + title + "\n:::"
    else:
        out = title + "\n\n" + tab
    for notes in re.findall(r"\\begin\{flushleft\}.*?\\end\{flushleft\}", block, re.S):
        out += "\n\n" + prose(notes)
    return out


def chapter(text):
    blocks = []
    pos = eq = 0
    group = []
    for m in re.finditer(r"\\begin\{(figure|table|longtable|equation)\}.*?\\end\{\1\}", text, re.S):
        before = prose(text[pos:m.start()]).strip()
        pos = m.end()
        if m[1] == "figure" and not LABEL.search(m[0]):
            assert group and not before
            group.append(m[0])
            continue
        if group:
            blocks.append(figure(group))
            group = []
        if before:
            blocks.append(before)
        if m[1] == "figure":
            group.append(m[0])
        elif m[1] == "equation":
            eq += 1
            label = LABEL.search(m[0])
            ident = key(label[1]) if label else "eq-" + key(LABEL.search(text)[1]) + "-" + str(eq)
            expr = LABEL.sub("", m[0].split(r"\begin{equation}")[1].split(r"\end{equation}")[0]).strip()
            expr = re.sub(r"\\text\{\\textsc\{(.*?)\}\}", lambda x: r"\mathrm{" + x[1].upper() + "}", expr)
            blocks.append("$$\n" + expr + "\n$$ {#" + ident + "}")
        else:
            blocks.append(table(m[0]))
    if group:
        blocks.append(figure(group))
    blocks.append(prose(text[pos:]))
    result = re.sub(r"\n{3,}", "\n\n", "\n\n".join(blocks).strip())
    return result.replace("\n", "\n\n" + INCLUDE + "\n", 1) + "\n"


def introduction():
    # The web abstract is the author's addition. Keep it separate from the TeX import.
    text = read_tex("common/characteristic")
    text = text.replace(r"\input{common/my_papers}", read_tex("common/my_papers"))
    text = re.sub(r"\\ifsynopsis.*?\\else(.*?)\\fi\b", r"\1", text, flags=re.S)
    text = re.sub(r"\\phantomsection|\\addcontentsline[^\n]*", "", text)
    text = re.sub(r"\\section\*\{([^}]+)\}", r"\n\n## \1\n\n", text)
    text = replace_args(text, r"\\textbf", lambda value: "**" + value + "**")

    def numbered(m):
        items = re.split(r"\\item\b", m[1])[1:]
        lines = []
        for i, item in enumerate(items, 1):
            paragraphs = re.split(r"\n\s*\n", item.strip())
            body = "\n\n   ".join(" ".join(p.split()) for p in paragraphs)
            lines.append(f"{i}. {inline(body)}")
        return "\n\n".join(lines)

    blocks = []
    pos = 0
    for m in re.finditer(r"\\begin\{enumerate\}(?:\[[^]]*\])?(.*?)\\end\{enumerate\}", text, re.S):
        blocks.extend([prose(text[pos:m.start()]).strip(), numbered(m)])
        pos = m.end()
    blocks.append(prose(text[pos:]).strip())
    body = re.sub(r"\n{3,}", "\n\n", "\n\n".join(blocks).strip())
    return ("# Введение {.unnumbered}\n\n" + INCLUDE
            + "\n\n## Аннотация\n\n{{< include common/abstract.qmd >}}\n\n" + body
            + "\n\n## Структура и содержание диссертации\n\n"
            "Диссертация состоит из введения, трёх глав, заключения и одного приложения. "
            "В электронной версии 32 рисунка и 21 таблица. "
            "Список литературы содержит 174 наименования.\n\n{{< include common/review.qmd >}}\n")


def pdf_pages():
    toc = SRC / "dissertation.toc"
    if not (SRC / "dissertation.pdf").is_file() or not toc.is_file():
        return {}
    starts = re.findall(r"^\\contentsline \{(?:chapter|appendix)\}.*\}\{(\d+)\}\{(?:chapter|appendix)",
                        toc.read_text(), re.M)
    names = ("introduction", "part1", "part2", "part3", "conclusion", "references", "appendix")
    if len(starts) != len(names):
        raise ValueError("Проверьте структуру dissertation.toc перед привязкой страниц PDF")
    return dict(zip(names, starts))


def write_book():
    pages = pdf_pages()
    chapters = {
        "introduction": introduction(),
        "conclusion": "# Заключение {.unnumbered}\n\n" + INCLUDE
                      + "\n\n" + prose(read_tex("common/concl")).strip() + "\n",
        "references": "# Список литературы {.unnumbered}\n\n::: {#refs}\n:::\n",
    }
    for name in ("part1", "part2", "part3", "appendix"):
        text = read_tex("Dissertation/" + name)
        if name == "part3":
            text = text.replace("tab:time_stat", "tab:time_stat_pg")
        chapters[name] = chapter(text)
    for name, content in chapters.items():
        if name in pages:
            page = pages[name]
            link = f"[Открыть в PDF · с. {page}](latex_src/dissertation.pdf#page={page})" \
                   '{.pdf-page target="_blank" rel="noopener"}'
            content = content.replace("\n", "\n\n" + link + "\n", 1)
        (ROOT / (name + ".qmd")).write_text(content)
    (ROOT / "common/review.qmd").write_text(prose(read_tex("common/section_review")).strip() + "\n")


if __name__ == "__main__":
    if not (SRC / "Dissertation/part1.tex").is_file():
        sys.exit("Не найден latex_src/Dissertation/part1.tex. Проверьте исходники перед импортом.")
    figures(refresh="--refresh-images" in sys.argv)
    if "--write" in sys.argv:
        write_book()

