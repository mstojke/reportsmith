# reportsmith

[![Tests](https://github.com/mstojke/reportsmith/actions/workflows/tests.yml/badge.svg)](https://github.com/mstojke/reportsmith/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/mstojke/reportsmith/badges/coverage.json)](https://github.com/mstojke/reportsmith/actions/workflows/tests.yml)
[![Examples](https://img.shields.io/badge/examples-live-1d4ed8)](https://mstojke.github.io/reportsmith/)

A small, dependency-free Python library for building reports programmatically and exporting them to **Markdown**, a **standalone styled HTML** document, **LaTeX**, **Word** (`.docx`), or (optionally) **PDF**.

**[See the examples →](https://mstojke.github.io/reportsmith/)** every example report, rendered in all five formats, with the script that made it.

## Features

- Fluent builder API with chainable methods and nested sections (`with report.section(...)`)
- Table of contents in every format: linked lists in Markdown/HTML, `\tableofcontents` in LaTeX, clickable entries with page numbers in PDF
- Tables straight from data: lists of dicts, CSV files, or pandas DataFrames, with number formatting, missing-value placeholders, and automatic right-alignment of numeric columns
- Table styling: column widths, striped rows, a totals footer, merged cells and grouped headers, and coloured / bold cells (`Cell(...)`, or `styles=` rules for data tables)
- Elements: headings, paragraphs, tables (with alignment and captions), bullet/numbered lists (nestable), definition lists, task lists, page breaks, code blocks, block quotes, images, horizontal rules, and format-specific raw passthrough
- Inline formatting helpers: `bold()`, `italic()`, `code()`, `link()`, `strike()`, `sub()`, `sup()`, `math()`, and numbered `footnote()`s — rendered natively in every format
- Inline styles nest: `bold(link("docs", url))`, `italic(["see ", bold("this")])`
- Markdown input: `report.markdown(text)` turns Markdown into sections, lists, tables, callouts and more, for any output format, with captions, labels and references as in Pandoc
- Command line tool: `reportsmith build report.md -o report.pdf`
- One `Theme(accent=..., heading_color=..., font=...)` for HTML, LaTeX, PDF and Word
- Page setup: `Page(size="letter", orientation="landscape", margins=20)`, and landscape sections in portrait reports
- Figures from image files, image bytes, or matplotlib plots, with numbered captions ("Figure 1", "Table 2") and `ref()` cross-references; lists of figures and tables
- Math in TeX: inline `math()` and numbered display `equation()`s, including `aligned`, `cases` and matrices — typeset in LaTeX, Markdown (`$...$`, rendered by GitHub), HTML (MathJax, optionally embedded for offline viewing), Word (editable equations), and PDF (matplotlib's mathtext, with a Unicode fallback)
- Optional section numbering ("1", "1.1") in every format, with `ref()` to sections
- Running page headers and footers with page numbers ("Page 3 of 12") in PDF, LaTeX, and printed HTML
- Cover pages with an optional logo, organization name, and confidentiality note (`Report(cover=Cover(...))`)
- Callouts (note, tip, important, warning, caution): GitHub alerts in Markdown, coloured boxes in HTML, LaTeX and PDF
- Correct escaping everywhere: HTML entities, Markdown table pipes, code fences that widen when the source contains ` ``` `
- HTML export ships with a clean embedded stylesheet — automatic, light, or dark theme, plus a print stylesheet — that you can extend or replace with your own CSS
- Optional syntax highlighting of code blocks in HTML, LaTeX, and PDF (`pip install reportsmith[highlight]`, via Pygments)
- Document metadata (author, description, keywords, language) in HTML `<meta>` tags, PDF properties, LaTeX PDF fields, and optional Markdown front matter
- Built-in labels ("Figure", "Contents", "Note", ...) in the report's language — Czech, Dutch, English, French, German, Italian, Polish, Portuguese, Spanish, Swedish — with `labels=` to override any of them
- Reusable content: build sections on their own and `add()` them anywhere, or `extend()` one report with another — heading levels adapt, and `label_prefix` keeps cross-references working
- LaTeX export: a compilable document (pdfLaTeX/XeLaTeX/LuaLaTeX) with booktabs tables, framed code blocks, hyperlinks, and PDF bookmarks — or a body fragment to `\input` into your own document
- Optional PDF export (`pip install reportsmith[pdf]`, via fpdf2): matching styling, PDF bookmarks from sections, clickable links, auto-detected Unicode system fonts
- Word export with no extra packages: built-in heading styles, a Word table of contents, real footnotes, Word lists, tables with repeating headers, embedded figures, page-number fields in headers and footers
- No required dependencies; Python 3.9+

## Installation

```bash
pip install -e .
```

Or just copy the `reportsmith/` package into your project — it has no dependencies.

## Quick start

```python
from reportsmith import Report, bold, link

report = Report("Q3 Sales Report", author="Jane Doe", subtitle="Quarterly summary")
report.toc()                         # table of contents

with report.section("Overview") as s:
    s.paragraph(["Revenue was ", bold("up 12%"), " quarter over quarter."])
    s.table(
        ["Region", "Revenue"],
        [["EMEA", "$1.2M"], ["APAC", "$0.9M"]],
        caption="Revenue by region",
        align=["left", "right"],
    )

with report.section("Next steps") as s:
    s.numbered_list([
        "Expand APAC sales team",
        ["Review ", link("pricing proposal", "https://example.com/pricing")],
    ])

print(report.to_markdown())          # Markdown string
print(report.to_html())              # standalone HTML page
report.save_markdown("report.md")
report.save_html("report.html")
report.save_latex("report.tex")    # compile with pdflatex/xelatex/lualatex
report.save_docx("report.docx")    # Word, no extra packages
report.save("report.pdf")          # any format, chosen by the file extension
```

Run `python example.py` for a fuller demo that writes `example_report.md`, `example_report.html`, `example_report.tex`, `example_report.docx`, and `example_report.pdf`.

## Command line

Turn a Markdown file into a report without writing any Python:

```bash
reportsmith build report.md -o report.pdf
```

Repeat `-o` for several formats, and set the rest with options or front matter:

```bash
reportsmith build report.md -o report.pdf -o report.docx --toc --cover --author "Jane Doe" --accent "#0f766e"
```

See `reportsmith build --help` and the [user guide](https://github.com/mstojke/reportsmith/blob/main/docs/user-guide.md#command-line).

## Examples

The **[examples site](https://mstojke.github.io/reportsmith/)** shows every example in one place — each report as HTML, PDF, Word, Markdown and LaTeX, next to its source:

| Example | Shows |
| --- | --- |
| [Quick start](https://mstojke.github.io/reportsmith/#quick-start) | Sections, inline formatting, tables, lists, code |
| [Table of contents](https://mstojke.github.io/reportsmith/#table-of-contents) | Multi-level TOC in every format |
| [Tables from data](https://mstojke.github.io/reportsmith/#tables-from-data) | Records, CSV, and pandas DataFrames |
| [Table styling](https://mstojke.github.io/reportsmith/#table-styling) | Column widths, stripes, totals, coloured cells |
| [Figures and cross-references](https://mstojke.github.io/reportsmith/#figures-and-cross-references) | matplotlib figures, numbered captions, `ref()` |
| [Callouts and inline styles](https://mstojke.github.io/reportsmith/#callouts-and-inline-styles) | Notes and warnings, footnotes, strikethrough, sub/superscript |
| [Lists and page breaks](https://mstojke.github.io/reportsmith/#lists-and-page-breaks) | Definition and task lists, page breaks, `save()` |
| [Headers, footers and section numbering](https://mstojke.github.io/reportsmith/#headers-footers-and-section-numbering) | Page numbers, running headers, numbered sections |
| [Cover page](https://mstojke.github.io/reportsmith/#cover-page) | A title page with a logo, organization and note |
| [Themes, page setup and Markdown](https://mstojke.github.io/reportsmith/#themes-page-setup-and-markdown) | Brand colours and fonts, landscape Letter pages, Markdown input |
| [Math](https://mstojke.github.io/reportsmith/#math) | Inline math, numbered equations, references to them |
| [Translated labels](https://mstojke.github.io/reportsmith/#translated-labels) | A Polish report: captions, TOC and callouts in the report's language |
| [Merging, metadata and highlighting](https://mstojke.github.io/reportsmith/#merging-metadata-and-highlighting) | Combining reports, themes, syntax highlighting |

The sources are in [`examples/`](https://github.com/mstojke/reportsmith/tree/main/examples). The site is rebuilt from `main` on every push by the [Examples site workflow](https://github.com/mstojke/reportsmith/actions/workflows/pages.yml).

## Documentation

- **[User Guide](https://github.com/mstojke/reportsmith/blob/main/docs/user-guide.md)** — a walkthrough of every feature with examples: sections, inline formatting, tables, lists, raw passthrough, HTML customization, and escaping behavior.
- **[API Reference](https://github.com/mstojke/reportsmith/blob/main/docs/api-reference.rst)** — signatures, parameters, and exceptions for every public class and function (reStructuredText, Sphinx-ready).

The docs are also a buildable Sphinx site:

```bash
pip install -e .[docs]
```

```bash
python -m sphinx -b html docs docs/_build/html
```

Then open `docs/_build/html/index.html`.

## API overview

### `Report(title, author="", date=None, subtitle="", ..., cover=False)`

`date` accepts a string, `datetime.date`, or `datetime.datetime`; it defaults to today. `cover=True` (or `cover=Cover(logo=..., organization=..., note=...)`) puts the title on a cover page of its own. `language="pl"` (and nine other languages) translates the built-in labels; `labels={"figure": "Fig."}` overrides single ones. `page=Page(...)` sets the paper size, orientation and margins, and `theme=Theme(...)` the colours and fonts.

Builder methods (all chainable, also available on sections):

| Method | Adds |
| --- | --- |
| `section(title, label="", landscape=False)` | Nested section; heading level tracks nesting depth. Usable as a context manager; `label` makes it referable with `ref()`; `landscape=True` puts it on landscape pages. |
| `heading(text, level=None)` | Explicit heading (level defaults to the container's depth + 1) |
| `paragraph(content)` | Paragraph |
| `quote(content)` | Block quote |
| `code(source, language="")` | Fenced/`<pre>` code block |
| `equation(tex, label="")` | Display equation in TeX; labelled equations are numbered and referable with `ref()` |
| `bullet_list(items)` / `numbered_list(items, start=1)` | List; items may be text or a nested `ListElement` |
| `definition_list(items)` | `(term, definition)` pairs or a mapping |
| `task_list(items)` | Checklist of `(done, text)` pairs |
| `page_break()` | New page in PDF/LaTeX, and when printing HTML |
| `table(headers, rows, caption="", align=None, label="", widths=None, striped=False, footer=None, header_groups=None)` | Table; `align` entries are `"left"`, `"center"`, `"right"`; captioned tables are numbered; cells may be `Cell(..., color=, background=, bold=, colspan=, rowspan=)` |
| `table_from_records(records)` / `table_from_csv(source)` / `table_from_dataframe(df)` | Table built from data; options `columns`, `headers`, `formats`, `missing`, `align`, `caption` |
| `figure(source, caption="", alt="", label="", width=None)` | Figure from an image path, image bytes, or a plot; captioned figures are numbered |
| `image(src, alt="", title="")` | Image (unnumbered; may be a remote URL) |
| `horizontal_rule()` | Rule |
| `raw(content, format="both")` | Verbatim content for `"markdown"`, `"html"`, `"latex"`, or `"both"` (Markdown + HTML) |
| `markdown(text, math=True)` | Content written in Markdown; headings become nested sections |
| `toc(title=None, depth=3)` | Table of contents for the whole report, titled "Contents" in the report's language unless `title` is given; `depth` 1–5 sets how many heading levels are listed |
| `list_of_figures(title=None)` / `list_of_tables(title=None)` | List of all captioned figures or tables |
| `callout(kind="note", content=None, title="")` | Callout box (`"note"`, `"tip"`, `"important"`, `"warning"`, `"caution"`); returns the callout, usable as a context manager |
| `add(element)` | Any pre-built element; a standalone `Section` or `Callout` is re-levelled to fit |
| `extend(source, label_prefix="")` | Copies of another report's / section's content (or a list of elements), re-levelled; `label_prefix` renames labels and their `ref()`s |

Anywhere text is accepted you may pass a plain string or a list mixing strings with `bold()`, `italic()`, `code()`, `math(tex)`, and `link(text, href)` spans. Text styles and link text can themselves contain spans.

### Export

- `report.to_markdown(front_matter=False)` → GitHub-flavored Markdown string; `front_matter=True` adds a YAML metadata block
- `report.to_html(full_document=True, css=None, theme="auto", highlight=False, mathjax=True)` → HTML string; `full_document=False` returns just the body fragment, `css=` replaces the default stylesheet, `theme=` is `"auto"`, `"light"`, or `"dark"`, and `mathjax=` controls the MathJax script added when the report has math (a URL, `"embed"` to embed MathJax for offline viewing, or `False`)
- `report.to_latex(full_document=True, document_class="article", class_options="11pt,a4paper", preamble="", numbered=False)` → LaTeX source; `full_document=False` returns just the body, `preamble=` is appended to the built-in preamble
- `report.to_pdf(fonts=None, mono_fonts=None, highlight=False)` → PDF bytes (requires the `pdf` extra); pass TTF path quadruples to control typefaces
- `report.to_docx(highlight=False)` → Word document bytes; needs no extra packages
- `highlight=True` on the HTML, LaTeX, PDF, and Word exports colours code blocks (requires the `highlight` extra)
- `report.save_markdown(path)` / `report.save_html(path, ...)` / `report.save_latex(path, ...)` / `report.save_pdf(path, ...)` / `report.save_docx(path, ...)` → write to a file, return the `Path`
- `report.save(path, **options)` → the same, with the format chosen by the extension (`.md`, `.html`, `.tex`, `.pdf`, `.docx`)

## Running tests

Install the development dependencies (pytest, coverage, the optional fpdf2, pandas, matplotlib and Pygments integrations, pypdf and python-docx for checking PDF and Word output, ruff and mypy):

```bash
pip install -e .[dev]
```

The test suite lives in `tests/`. Tests for optional integrations are skipped when their package isn't installed.

```bash
python -m pytest
```

With a coverage report:

```bash
python -m pytest --cov=reportsmith --cov-report=term-missing
```

Lint and type-check:

```bash
ruff check .
```

```bash
mypy
```

CI runs all of these on Python 3.9–3.14, runs the suite once more with no optional dependencies installed, and compiles the LaTeX output of every example with pdfLaTeX, XeLaTeX, and LuaLaTeX.

## Changelog

See [CHANGELOG.md](https://github.com/mstojke/reportsmith/blob/main/CHANGELOG.md) — the format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## License

MIT
