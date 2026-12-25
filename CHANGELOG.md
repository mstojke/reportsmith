# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

### Changed

### Fixed

## [1.0.0] - 2026-12-25

### Added

- Nested inline styles: `bold()`, `italic()`, `strike()`, `sub()`, `sup()`
  and the text of `link()` take other spans, or a list mixing them with
  strings, so bold links and bold italic work in every format. A link can't
  contain another link, `ref()` or `footnote()`. (In PDF table cells a link's
  text has one style throughout.)
- Page setup: `Report(page=Page(size, orientation, margins))`, or just a size
  name (`page="letter"`), for PDF, Word, LaTeX and printed HTML. Sizes are
  A3, A4, A5, Letter, Legal, Tabloid or `(width, height)` in millimetres.
- Themes: `Report(theme=Theme(accent, heading_color, font, mono_font))`
  applies one set of colours and fonts to HTML, LaTeX, PDF and Word. PDF
  export finds installed TrueType fonts by family name, and warns when there
  is none. `theme_css(theme, brand)` gives the HTML stylesheet with a theme.
- Markdown input: `markdown(text)` on reports, sections and callouts turns
  Markdown into elements, with headings as nested sections. It reads GitHub's
  tables, task lists, alerts, footnotes and math too, and needs no extra
  packages.
- Command line tool: `reportsmith build report.md -o report.pdf` turns a
  Markdown file into any of the formats (repeat `-o` for several). Title,
  author, table of contents, page setup, theme and more come from options or
  from front matter in the file. Also available as `python -m reportsmith`.
- Captions, labels and references in Markdown input, written as in Pandoc:
  `![Sales](sales.png){#fig:sales width=60%}` is a numbered figure,
  `Table: Costs {#tbl:costs}` captions a table, `{#eq:x}` and `{#sec:x}` label
  equations and headings, and `[@fig:sales]` refers to any of them.
  `{.landscape}` after a heading gives a landscape section, and `{.striped}`
  after a table's caption shades its rows.
- Merged table cells: `Cell(..., colspan=2, rowspan=3)` in rows, `colspan` in
  the footer, and `header_groups=[...]` for a row of headings above the
  headers. Markdown, which can't merge cells, leaves the rest of them empty.
- Landscape sections: `section(title, landscape=True)` puts a section on
  landscape pages in a portrait report, in PDF, Word, LaTeX and printed HTML.
- `list_of_figures()` and `list_of_tables()`, with page numbers in PDF, Word
  and LaTeX, titled in the report's language. On the command line:
  `--list-of-figures` and `--list-of-tables`.
- `numbered_list(items, start=...)` counts from another number.
- `examples/theme_example.py` and `examples/layout_example.py`, on the
  examples site and compiled by the CI LaTeX job.

### Changed

- Figures that would be taller than the page are scaled down to fit it in PDF
  and Word, instead of running off it.

### Fixed

- PDF: a table after a code block no longer takes on its grey background.
- PDF: a reference to a figure that moved to the next page now links to that
  page, not to the one before.
- Markdown: lists nested in a numbered list are indented enough to be read as
  nested, and paths of figures with spaces in them are valid links.
- LaTeX: a space after `{page}` in a header or footer is no longer lost
  ("Page 1of 7").
- Markdown input: text made to be hard to match, such as a heading with a very
  long run of spaces or a long unfinished `{a=b=...`, no longer takes very long
  to read. Headings and `{#label .class key=value}` attributes are now read in
  time proportional to their length, with the same results.

## [0.9.0] - 2026-11-06

### Added

- Word export: `to_docx()`, `save_docx()`, and `.docx` in `save()`, with no
  extra packages (the Office Open XML is written with the standard
  library). Headings use Word's built-in heading styles; the table of
  contents is a Word TOC field that Word fills with page numbers when the
  file is opened; footnotes are Word footnotes; lists use Word numbering;
  tables repeat their header row and keep widths, stripes, totals rows and
  cell colours; figures are embedded pictures; `ref()` links to bookmarks;
  callouts, covers, section numbering, translated labels and running
  headers/footers with PAGE / NUMPAGES fields carry over. `highlight=True`
  colours code blocks. `DocxRenderer` is exported.
- Every example writes a `.docx` too, and the examples site links it.
- Editable Word equations: math in Word output is native Office Math,
  converted from the TeX by the new `reportsmith.omml.tex_to_omml` —
  fractions, roots, scripts, big operators with limits, delimiters,
  accents, functions, text, font commands, and the `matrix` / `pmatrix` /
  `bmatrix` / `vmatrix` / `cases` / `aligned` / `gathered` / `array`
  environments. Numbered equations keep "(n)" at the right margin.
- SVG in Word: SVG figures are embedded as SVG and plots as SVG plus a PNG
  copy, so Word 2016 and later show vector images.
- Multi-line math in PDF: `aligned`, `cases`, matrices, `array`,
  `gathered` and `\\` line breaks are typeset cell by cell with
  matplotlib's mathtext and assembled, with delimiters drawn to height,
  also inside larger expressions. TeX spellings mathtext lacks (`\le`,
  `\ge`, `\implies`, `\iff`, `\tfrac`, ...) now work too.
- Offline HTML math: `to_html(mathjax="embed")` embeds MathJax's SVG build
  in the page (downloaded once and cached), and `mathjax=Path(...)` embeds
  a local MathJax build, so math displays without a network connection.
- The math example adds a multi-line `cases` equation.

### Changed

- The Word cover's note sits in the cover page's own footer, at the foot
  of the page, as in the PDF.

## [0.8.0] - 2026-11-05

### Added

- Cover pages: `Report(cover=True)` puts the title, subtitle, author and
  date on a page of their own, and `Report(cover=Cover(logo=...,
  logo_width=..., organization=..., note=...))` adds a logo (path, image
  bytes or plot), an organization name and a note at the foot of the
  page. In PDF and LaTeX (a `titlepage`) the cover is page 1 with no
  header or footer, and the content starts on page 2; in HTML it is a
  centred title area that fills the first printed page; in Markdown, the
  title block with the logo, organization and note.
- `examples/cover_example.py`, on the examples site and compiled by the CI
  LaTeX job.
- Math written in TeX: inline `math(r"E = mc^2")` anywhere text is
  accepted, and display `equation(tex, label="")`. Labelled equations are
  numbered "(1)", "(2)", ... and `ref()` refers to them ("Equation 1").
  LaTeX typesets them natively (`amsmath` is now loaded); Markdown uses
  `$...$` / `$$...$$` (rendered by GitHub); HTML loads MathJax from a CDN
  when the report has math (`to_html(mathjax=...)` takes another URL or
  `False`); PDF typesets display equations with matplotlib's mathtext when
  installed, and shows inline math (and anything mathtext can't parse) as
  Unicode text ("α² ≤ π").
- `examples/math_example.py`, on the examples site and compiled by the CI
  LaTeX job.
  - Built-in labels in the report's language: `Report(language="pl")` writes
  "Rysunek 1", "Tabela 1", "Równanie 1", "Spis treści", "Uwaga", "Autor:"
  and so on. Czech, Dutch, English, French, German, Italian, Polish,
  Portuguese, Spanish and Swedish are included (by primary subtag, so
  `"de-CH"` works); other languages use English. `Report(labels={...})`
  overrides single labels, e.g. `{"figure": "Fig."}`. LaTeX output sets
  `\figurename`, `\tablename` and `\contentsname` to match.
- `examples/labels_example.py`, on the examples site and compiled by the CI
  LaTeX job.

### Changed

- `toc()` and `TableOfContents` default to `title=None`, meaning the
  report's "Contents" label; passing a title (or `""` for none) works as
  before. Callout titles likewise default to the label for their kind.

## [0.7.1] - 2026-11-04

### Added

- An examples website on GitHub Pages (https://mstojke.github.io/reportsmith/):
  every example rendered as HTML, PDF, Markdown and LaTeX next to its
  source, with an index page built by reportsmith itself. The
  `Examples site` workflow rebuilds it from `main` on every push, and the
  README links to each example.

## [0.7.0] - 2026-11-04

### Added

- Running page headers and footers: `Report(header=..., footer=...)`, each
  a string (centred) or a `(left, centre, right)` tuple with `{page}`,
  `{pages}`, `{title}`, `{subtitle}`, `{author}` and `{date}`
  placeholders. Rendered in PDF (page margins), LaTeX (`fancyhdr`, with
  `lastpage` for `{pages}`) and printed HTML (`@page` margin boxes; see
  `reportsmith.renderers.html.page_css()`). The header is left off the
  first page.
- Section numbering in every format: `Report(section_numbers=True)` (three
  levels) or a depth 1–5 numbers sections and headings "1", "1.1", ... in
  headings, tables of contents and PDF bookmarks, matching LaTeX.
- Section labels: `section(title, label="...")`, so `ref()` can point to a
  section ("Section 2.1", or the section's title when it isn't numbered).
  `extend(..., label_prefix=...)` prefixes section labels too.
- `examples/pages_example.py`, also compiled by the CI LaTeX job.
- Table styling, on `table()`, `Table` and the `table_from_*` helpers:
  `widths=` (relative column widths), `striped=True` (shaded alternate
  rows) and `footer=` (a bold totals row, `<tfoot>` in HTML).
- Styled cells: `Cell(content, color=..., background=..., bold=...)` in
  table rows and footers, with named colours (`red`, `green`, `amber`,
  `blue`, `gray`) that follow the HTML theme, or hex values. Markdown shows
  the bold only.
- `styles=` for tables built from data: per-column functions that style
  cells from their raw values (e.g. negative numbers in red).
- `examples/table_styling_example.py`, also compiled by the CI LaTeX job.

### Changed

- PDF output and printed HTML now show a centred page number by default
  (`footer="{page}"`), as LaTeX already did. Pass `footer=None` to remove
  it.
- The LaTeX preamble now sets up the page style with `fancyhdr` and
  `lastpage`, and always sets `secnumdepth` (`0` unnumbered, `3` with
  `numbered=True`, or the `section_numbers` depth).
- In LaTeX, headings inside callouts are unnumbered (starred), so they stay
  out of the numbering and the table of contents, as in the other formats.
- The LaTeX preamble also loads `array` and `colortbl`, for column widths
  and cell colours. The HTML stylesheet has variables for the table colours
  (`--stripe`, `--cell-<name>`, `--cell-bg-<name>`) in every theme.

## [0.6.0] - 2026-10-22

### Added

- Definition lists (`definition_list(items)`, `DefinitionList`) from
  `(term, definition)` pairs or a mapping: `- **Term**: definition` in
  Markdown, `<dl>` in HTML, `description` in LaTeX, and an indented layout
  in PDF.
- Task lists (`task_list(items)`, `TaskList`) from `(done, text)` pairs:
  GitHub `- [x]` / `- [ ]` in Markdown, disabled checkboxes in HTML,
  ☒ / ☐ in LaTeX, and drawn checkboxes in PDF.
- Page breaks (`page_break()`, `PageBreak`): a new page in PDF (never a
  blank one), `\clearpage` in LaTeX, and a print-only break in HTML.
- `report.save(path, **options)`, which picks the format from the file
  extension (`.md`, `.markdown`, `.html`, `.htm`, `.tex`, `.pdf`) and passes
  options to the matching `save_*` method.
- `examples/lists_example.py`, also compiled by the CI LaTeX job.
- Report metadata: `Report(description=..., keywords=[...], language="en")`.
  It goes into HTML `<meta>` tags and `lang`, PDF document properties
  (subject, keywords, language, and `reportsmith <version>` as creator),
  LaTeX `\hypersetup` PDF fields, and — with `front_matter=True` on
  `to_markdown()` / `save_markdown()` — a YAML front matter block.
- HTML themes: `to_html(theme="auto" | "light" | "dark")`;
  `reportsmith.renderers.html.theme_css()` returns each stylesheet.
- A print stylesheet in the default CSS: light colours, no figures,
  tables, code blocks or callouts split across pages, headings kept with
  their text, and external link addresses printed after the link.
- Optional syntax highlighting (`highlight=True` on the HTML, LaTeX and PDF
  exports), via Pygments as the new `highlight` extra
  (`pip install reportsmith[highlight]`). Off by default; code blocks in
  languages Pygments doesn't know stay plain.
- `extend(source, label_prefix="")` copies another report's, section's or
  callout's content (or a list of elements) into a container, re-levelled
  to fit; the source's table of contents is skipped, and `label_prefix`
  renames labels together with the `ref()`s pointing to them.
- `examples/merge_example.py`, also compiled by the CI LaTeX job.

### Changed

- The `pdf` extra now requires `fpdf2>=2.8.4`, the oldest version CI
  tests; older versions lack features the PDF renderer uses.
- The LaTeX preamble loads `amssymb`, for the task list checkboxes.
- `add()` now re-levels a `Section` or `Callout` (and its subsections and
  default-levelled headings) to fit where it is added, so a section built
  on its own gets the right heading level. Adding a `Report` raises
  `TypeError`; use `extend()`.
- The default stylesheet's colours are all CSS variables, including the
  callout colours (`--note`, `--tip`, `--important`, `--warning`,
  `--caution`), so a theme or a custom `:root` rule can change them.
- A duplicate label error now suggests `extend(..., label_prefix=...)`.
- The `dev` extra now includes Pygments.

## [0.5.0] - 2026-10-19

### Added

- Figures (`figure(source, caption="", alt="", label="", width=None)`,
  `Figure`) from an image file, image bytes (PNG, JPEG, GIF, SVG), or a
  matplotlib plot (any object with `savefig()`; matplotlib is not a
  dependency). HTML embeds generated images as data URIs; `save_markdown()`
  and `save_latex()` write them to a `<name>_files/` folder (plots as
  vector PDF for LaTeX); `to_markdown()` / `to_latex()` take `assets_dir`.
- Numbered captions: captioned figures and tables are numbered "Figure 1",
  "Table 1", ... in document order, in every format.
- Cross-references: `label=` on figures and tables, and `ref(label, text="")`
  inline, rendered as "Table 1" (or custom text) — a link in HTML, LaTeX and
  PDF. Duplicate or unknown labels raise `ValueError`.
- CI now also tests on Python 3.14, and the LaTeX job also compiles the
  figures example.
- Coverage badge in the README. On each push to `main`, CI measures
  coverage and commits a shields.io endpoint file to a separate `badges`
  branch, so no third-party coverage service or secret is needed.

### Changed

- GitHub Actions updated to their Node.js 24 releases, ending the Node.js
  20 deprecation warnings: `actions/checkout` v7, `actions/setup-python`
  v7, `actions/upload-artifact` v7 and `actions/download-artifact` v8
  (which now fails a release build on an artifact checksum mismatch
  instead of warning).
- The Python version test matrix runs on `ubuntu-24.04` instead of
  `ubuntu-latest`, because there is no Python 3.9 build for Ubuntu 26.04.
- Table captions now carry their number ("Table 1: Sales") in Markdown,
  HTML and PDF, matching LaTeX, which already numbered them.
- In LaTeX, a plain `image()` caption is now unnumbered (`\caption*`), so
  only `figure()` captions take figure numbers. The preamble loads the
  `caption` package.
- The `dev` extra now includes matplotlib.

### Fixed

- PDF table cells keep bold, italic, strikethrough and clickable links
  instead of flattening everything to plain text. Text that looks like
  markup (`**`, `__`, `~~`, `--`) is still shown literally.
- PDF export with fpdf2 older than 2.8.6 (the newest available on
  Python 3.9): a link inside a table cell no longer crashes with
  `AttributeError: 'tuple' object has no attribute 'serialize'`, and
  backslashes in table cells and captions are no longer printed doubled.
  fpdf2 changed its markdown escaping in 2.8.6; both behaviours are now
  handled.

## [0.4.0] - 2026-10-18

### Added

- Callouts (`callout(kind, content=None, title="")`, `Callout`) in five
  kinds: note, tip, important, warning, caution. Usable as a context
  manager to hold paragraphs, lists, code, tables and nested callouts.
  Markdown renders GitHub alerts (`> [!NOTE]`); HTML a coloured box styled
  for light and dark mode; LaTeX a breakable `tcolorbox`; PDF a coloured
  bar and title that continue across page breaks.
- Inline styles `strike()`, `sub()` and `sup()`, rendered natively in all
  four formats.
- Footnotes (`footnote(text)`), numbered in document order: GitHub `[^n]`
  footnotes in Markdown, a linked notes list in HTML, `\footnote` in LaTeX
  (with a footnote-free short title for headings), and linked endnotes in
  PDF. Footnotes are kept out of TOC entries and heading anchors.
- `py.typed` marker: the package's type hints are now used by type
  checkers.
- CI workflow: tests on Python 3.9–3.13, a run with no optional
  dependencies, ruff and mypy, and compiling every example's LaTeX output
  with pdfLaTeX, XeLaTeX and LuaLaTeX.

### Changed

- The LaTeX preamble now also loads `ulem` (with `normalem`, so `\emph`
  is unchanged) and `tcolorbox`, and defines the `rscallout` environment.
- The `dev` extra now includes pandas, pypdf, ruff and mypy.

### Fixed

- Tests for optional integrations no longer skip their whole test module
  when fpdf2 or pandas is missing; only the tests that need them skip.
- The user guide's broken "Exporting to PDF" link now has a section to
  point to.

## [0.3.0] - 2026-10-15

### Added

- Table of contents (`toc(title="Contents", depth=3)`, `TableOfContents`)
  in all four formats. It lists every section and explicit heading up to
  `depth` levels. Markdown gets a nested list of links to GitHub-style
  heading anchors; HTML gets a styled `<nav class="toc">` with matching
  heading `id`s; LaTeX gets `\tableofcontents` with `tocdepth`; PDF gets
  clickable entries with page numbers, spanning as many pages as needed.
- Tables from data: `table_from_records()`, `table_from_csv()` and
  `table_from_dataframe()` (also `Table.from_records()` etc.). Options to
  select and relabel columns, format numbers per column or globally, set a
  placeholder for None/NaN/NA, and right-align numeric columns
  automatically. CSV numbers are parsed per column, keeping IDs with
  leading zeros as text. pandas is supported without being a dependency.

## [0.2.0] - 2026-08-26

### Added

- LaTeX export (`to_latex()` / `save_latex()`, `LatexRenderer`): a
  standalone document that compiles with pdfLaTeX, XeLaTeX, or LuaLaTeX, or
  a body fragment with `full_document=False`. Options for the document
  class, class options, extra preamble, and section numbering. Uses
  `booktabs`/`longtable` tables, framed `fancyvrb` code blocks, `hyperref`
  links and bookmarks, and figures for images; all text is LaTeX-escaped.
- `raw(content, format="latex")` for LaTeX-only passthrough content.

## [0.1.0] - 2026-08-26

### Added

- `Report` class with a fluent, chainable builder API and report metadata
  (title, subtitle, author, date).
- Nestable sections (`section()`, usable as context managers) with heading
  levels derived automatically from nesting depth (capped at 6).
- Block elements: headings, paragraphs, block quotes, fenced code blocks,
  bullet and numbered lists (nestable), tables with per-column alignment and
  captions, images, horizontal rules, and format-specific raw passthrough
  (`raw(content, format="markdown" | "html" | "both")`).
- Inline formatting helpers `bold()`, `italic()`, `code()`, and
  `link(text, href)`, accepted anywhere text is expected.
- Markdown export (`to_markdown()` / `save_markdown()`): GitHub-flavored
  output with escaped table pipes, `<br>` for newlines in cells, and code
  fences that widen when the source itself contains a fence.
- HTML export (`to_html()` / `save_html()`): standalone page with an
  embedded light/dark-aware stylesheet (replaceable via `css=`), or a body
  fragment with `full_document=False`; all content HTML-escaped.
- Optional PDF export (`to_pdf()` / `save_pdf()`, `pip install
  reportsmith[pdf]`, built on fpdf2): A4 output styled to match the HTML
  export, PDF outline bookmarks from sections, clickable links, embedded
  images with graceful placeholders for missing files, and auto-detected
  Unicode system fonts with a Latin-1 core-font fallback.
- Fail-fast validation (`ValueError` at construction) for heading levels,
  table row widths, column alignment values, and raw formats.
- Test suite (105 tests, ~99% line coverage) runnable with `python -m pytest`.
- Documentation: README, Markdown user guide, reStructuredText API
  reference, and a buildable Sphinx site using the Read the Docs theme
  (`pip install -e .[docs]`, then
  `python -m sphinx -b html docs docs/_build/html`).
- Packaging via `pyproject.toml` with optional extras: `pdf`, `dev`, `docs`.
