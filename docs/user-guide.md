# reportsmith — User Guide

`reportsmith` lets you build a report programmatically from typed elements and export it to **Markdown**, a **standalone styled HTML page**, **LaTeX**, or **PDF**. It has no dependencies and works on Python 3.9+.

This guide walks through every feature. For a terse signature-level listing, see the [API reference](api-reference.rst). To see finished reports in every format, browse the [examples site](https://mstojke.github.io/reportsmith/).

## Contents

1. [Creating a report](#creating-a-report) — including [metadata](#metadata), [language and labels](#language-and-labels), [cover pages](#cover-page), [page setup](#page-setup) and [themes](#themes)
2. [Sections](#sections) — including [landscape sections](#landscape-sections), [section numbering](#section-numbering) and [reusing and merging content](#reusing-and-merging-content)
3. [Text and inline formatting](#text-and-inline-formatting) — including [nested styles](#nested-styles), [footnotes](#footnotes) and [Markdown input](#markdown-input)
4. [Tables](#tables) — including [table styling](#table-styling), [merged cells](#merged-cells-and-grouped-headers) and [tables from data](#tables-from-data)
5. [Lists](#lists) — including [definition and task lists](#definition-lists-and-task-lists)
6. [Code blocks, quotes, images, rules](#code-blocks-quotes-images-rules) — including [syntax highlighting](#syntax-highlighting)
7. [Figures](#figures) — including [numbering and cross-references](#numbering-and-cross-references)
8. [Math](#math)
9. [Callouts](#callouts)
10. [Table of contents](#table-of-contents) — including [lists of figures and tables](#lists-of-figures-and-tables)
11. [Raw passthrough content](#raw-passthrough-content)
12. [Exporting](#exporting) — including [page headers, footers and numbers](#page-headers-footers-and-numbers)
13. [Exporting to LaTeX](#exporting-to-latex)
14. [Exporting to PDF](#exporting-to-pdf)
15. [Exporting to Word](#exporting-to-word)
16. [Command line](#command-line)
17. [Customizing the HTML output](#customizing-the-html-output)
18. [Escaping and safety](#escaping-and-safety)

---

## Creating a report

```python
from reportsmith import Report

report = Report(
    "Q3 Sales Report",              # required title (rendered as the H1)
    author="Jane Doe",              # optional
    subtitle="Quarterly summary",   # optional
    date="2026-08-26",              # optional; defaults to today
)
```

`date` accepts a string, a `datetime.date`, or a `datetime.datetime` — date objects are converted to ISO format. Pass `date=""` to omit the date line entirely.

The title, subtitle, author, and date render as a metadata header at the top of both exports.

All content methods return the container they were called on, so calls chain:

```python
report.paragraph("First.").paragraph("Second.").horizontal_rule()
```

### Metadata

Three more optional arguments describe the document rather than appear in it:

```python
report = Report(
    "Q3 Sales Report",
    author="Jane Doe",
    description="Quarterly sales by region, with targets for Q4",
    keywords=["sales", "quarterly", "EMEA"],
    language="en",                  # default "en"; e.g. "pl", "de-CH"
)
```

| Format | Where the metadata goes |
| --- | --- |
| HTML | `<html lang="...">` and `<meta>` tags for author, description, keywords, and generator (`reportsmith <version>`). |
| PDF | Document properties: title, author, subject (the description), keywords, language, and creator. |
| LaTeX | `\hypersetup` fields: `pdftitle`, `pdfauthor`, `pdfsubject`, `pdfkeywords`, `pdflang`. |
| Markdown | Only with `to_markdown(front_matter=True)` / `save_markdown(..., front_matter=True)`: a YAML block at the top (`title`, `subtitle`, `author`, `date`, `description`, `keywords`, `lang`) for static-site generators such as Jekyll, Hugo, or MkDocs. |

`keywords` must be a list (or other sequence) of strings; a single string raises `TypeError`.

### Language and labels

`language` also sets the words reportsmith writes itself: caption and reference names ("Figure 1", "Table 2", "Equation 1", "Section 3"), the table of contents title, callout titles, "Author:" / "Date:" in the title block, and the PDF's "Notes" section for footnotes.

```python
report = Report("Raport kwartalny", author="Dział analiz", language="pl")
# Captions read "Rysunek 1" and "Tabela 1", the TOC is titled "Spis treści",
# a warning callout is titled "Ostrzeżenie".
```

Included languages: Czech (`cs`), Dutch (`nl`), English (`en`), French (`fr`), German (`de`), Italian (`it`), Polish (`pl`), Portuguese (`pt`), Spanish (`es`) and Swedish (`sv`). Only the primary subtag counts, so `"de-CH"` and `"pt_BR"` work too; any other language uses the English labels.

`labels=` overrides single labels — to shorten them, fix a wording you prefer, or add a language that isn't included:

```python
Report("Q3 Report", labels={"figure": "Fig.", "section": "§"})
Report("Kvartalsrapport", language="da", labels={"figure": "Figur", "table": "Tabel", "contents": "Indhold"})
```

The keys are `figure`, `table`, `equation`, `section`, `contents`, `list_of_figures`, `list_of_tables`, `notes`, `author`, `date`, `note`, `tip`, `important`, `warning`, `caution`, `image` and `logo` (placeholders for missing images), and `back_to_reference` (the HTML footnote back-link's accessible name); an unknown key raises `ValueError`. `reportsmith.labels.TRANSLATIONS` holds the built-in tables.

A title you pass yourself — `toc(title=...)`, `callout(..., title=...)` — is used as given; leave it out to get the label. `toc(title="")` still means no title.

- **LaTeX** sets `\figurename`, `\tablename` and `\contentsname` to the labels, so LaTeX's own captions match. It doesn't load `babel`, whose language files aren't part of every TeX installation, so hyphenation stays English; add `preamble="\\usepackage[polish]{babel}"` (with the matching TeX Live language package) for proper hyphenation, keeping in mind that babel then sets those names itself.
- **Markdown** callouts use GitHub's alert syntax, which shows GitHub's own English heading ("Note"); pass `title=` to add one in your language.
- Dates are shown as given (ISO by default) and aren't localized.

### Cover page

`cover=True` replaces the title block with a cover page: the title, subtitle, author and date centred on a page of their own. Pass a `Cover` to add a logo, an organization name, and a note at the foot of the page:

```python
from reportsmith import Cover, Report

report = Report(
    "Market Entry Assessment",
    subtitle="Expanding into the Nordics",
    author="Strategy Office",
    cover=Cover(
        logo="logo.png",                  # path, image bytes, or a matplotlib figure
        logo_width=0.4,                   # fraction of the text width; default 0.3
        organization="Northwind Logistics",
        note="Confidential",
    ),
)
```

- **PDF and LaTeX:** the cover is page 1, with no running header or footer; the content starts on page 2. Page numbers count the cover, so the first content page shows "2" and `{pages}` is the total including the cover. LaTeX uses a `titlepage` environment instead of `\maketitle`.
- **HTML:** a centred title area at the top of the page; when printed, it fills the first page and the `@page` header and footer are left off it.
- **Markdown:** the logo, organization, title block and note, followed by a page-break `<div>` (as with `page_break()`).

The logo accepts the same sources as [figures](#figures): an SVG logo works in HTML, Markdown and PDF but not LaTeX, and a logo from bytes or a plot needs `save_latex()` (or `assets_dir=`) for LaTeX. `report.cover` can also be set after the report is created (`report.cover = True`). Only the report itself has a cover: `extend()` copies content, not covers.

### Page setup

`page=` sets the paper size, orientation and margins for PDF, Word, LaTeX and printed HTML. The default is portrait A4 with each format's own margins.

```python
from reportsmith import Page, Report

Report("Q3 Report", page="letter")                      # just the size
Report("Q3 Report", page=Page(size="a4", orientation="landscape", margins=20))
Report("Q3 Report", page=Page(size=(200, 200), margins=(25, 20, 25, 30)))
```

- **`size`** is `"a3"`, `"a4"`, `"a5"`, `"letter"`, `"legal"`, `"tabloid"`, or a `(width, height)` pair in millimetres.
- **`orientation`** is `"portrait"` or `"landscape"`. Named sizes are portrait unless you say otherwise.
- **`margins`** are in millimetres, in CSS order: one number, `(vertical, horizontal)`, or `(top, right, bottom, left)`.

It applies to the whole document. Pictures that would be taller than the page are scaled down to fit it. In LaTeX, the page is set with `geometry` and takes precedence over the paper in `class_options`; leave `size` at A4 to keep using `class_options="11pt,letterpaper"`. HTML looks the same on screen and uses the page only for printing. `report.page` can also be set after the report is created.

### Themes

A `Theme` gives every format the same colours and fonts:

```python
from reportsmith import Report, Theme

report = Report("Q3 Report", theme=Theme(
    accent="#0f766e",           # links and the cover's rule
    heading_color="#134e4a",    # the title and headings
    font="Georgia",             # text
    mono_font="Consolas",       # code
))
```

Every setting is optional. Colours are hex values or one of the [table cell colour names](#table-styling). Fonts are family names, and each format finds them in its own way:

| Format | Fonts |
| --- | --- |
| HTML | Named in the stylesheet, so the reader's computer needs the font; otherwise the default fonts are used. |
| Word | Named in the styles, so the reader's computer needs the font; otherwise Word substitutes one. |
| PDF | Embedded, so the font must be installed (as TrueType files) where the report is made. If it isn't, a default font is used and a warning is issued. `to_pdf(fonts=...)` takes font files instead. |
| LaTeX | Used by XeLaTeX and LuaLaTeX when installed; pdfLaTeX keeps its default. |

In HTML's dark mode, dark colours are lightened to stay readable; printing uses them as given. A custom `css=` replaces the theme along with the rest of the stylesheet; use [`theme_css()`](#customizing-the-html-output) to build on it. Markdown has no colours or fonts, so it is unaffected.

This is separate from `to_html(theme=...)`, which chooses between light and dark.

## Sections

`section(title)` adds a titled group of content. Sections nest to any depth, and the heading level is derived automatically from nesting depth: top-level sections render as `##` / `<h2>`, their children as `###` / `<h3>`, and so on (capped at level 6).

Sections support `with` syntax — this is purely for readable indentation and has no other effect:

```python
with report.section("Results") as s:
    s.paragraph("Overall results were positive.")
    with s.section("Details") as d:      # renders as h3
        d.paragraph("The fine print.")
```

The same works without `with`:

```python
s = report.section("Results")
s.paragraph("Overall results were positive.")
```

If you need an out-of-band heading (not tied to a section), use `heading(text, level=None)`; when `level` is omitted it defaults to one deeper than the container it's added to.

### Landscape sections

`landscape=True` turns the page sideways for one section, for a wide table or picture in an otherwise portrait report:

```python
with report.section("All regions", landscape=True) as s:
    s.table(...)
```

The section, with its subsections, starts on a new landscape page, and whatever follows it starts on a new portrait one. This works in PDF, Word, LaTeX and printed HTML; it changes nothing in Markdown, in HTML on screen, or when the whole report is [landscape](#page-setup) already. In LaTeX, running headers and footers stay on the page's long sides, as is usual there, and pictures in the section stay where they are in the text.

### Section numbering

`Report(section_numbers=True)` numbers sections and headings the way LaTeX does — "1", "1.1", "1.1.1" — in every format:

```python
report = Report("Annual Review", section_numbers=True)   # three levels deep
report = Report("Annual Review", section_numbers=2)      # or choose the depth (1-5)
```

Numbers appear in the headings and in every table of contents (Markdown TOC links still match the anchors GitHub generates for numbered headings). Deeper levels than the chosen depth stay unnumbered, as do headings inside callouts. Explicit `heading()`s are numbered like sections at their level, as in LaTeX. LaTeX's own `to_latex(numbered=True)` still works; `section_numbers` takes precedence when both are set.

Label a section to refer to it, just like figures and tables:

```python
with report.section("Methodology", label="method") as s:
    ...
report.paragraph(["As described in ", ref("method"), "..."])   # "Section 2"
```

`ref()` to a section renders as "Section 2.1" — or, when sections aren't numbered (or the section is deeper than the numbering), as the section's title. Section labels share one namespace with figure and table labels.

### Reusing and merging content

Build a section on its own and place it with `add()`; its heading level (and those of everything inside it) is fitted to where it lands:

```python
from reportsmith import Section

disclaimer = Section("About this report")
disclaimer.paragraph("Figures are unaudited.")
disclaimer.heading("Contact")               # moves with the section

report.add(disclaimer)                      # "About this report" becomes an h2
```

Headings added with `heading()` and no explicit `level` follow their section when it moves; headings with an explicit `level=` keep it.

`extend(source)` copies in the content of another report, section, or callout — or a list of elements — at the depth of the container you call it on. Copies are deep, so the same source can be merged into several places:

```python
annual = Report("Annual Report")
annual.toc()
for name, quarterly in [("Q1", q1_report), ("Q2", q2_report)]:
    with annual.section(name) as s:
        s.extend(quarterly, label_prefix=f"{name.lower()}-")
```

Here each quarterly report's top-level sections become subsections of "Q1", "Q2", ... Merging details:

- **Tables of contents** in a report or section you extend from are skipped (the TOC of the report you merge into already covers everything). A TOC in a plain list of elements is kept.
- **Labels**: merging two reports that both label a table `"sales"` would duplicate the label (a `ValueError` at render time). `label_prefix="q1-"` renames every figure and table label in the copies to `q1-sales` etc. *and* updates the `ref()`s in the copied text that point to them, so references keep working.
- **Figures** made from plot objects share the plot rather than copying it.
- `add()` and `extend()` can't put sections into a callout (`TypeError`), and `add()` doesn't accept a whole `Report` — use `extend()` to merge its content.

## Text and inline formatting

Everywhere text is accepted — paragraphs, headings, quotes, list items, table cells, section titles — you can pass:

- a plain string: `s.paragraph("Just text.")`
- a list mixing strings and inline spans:

```python
from reportsmith import bold, italic, code, link

s.paragraph([
    "Revenue was ", bold("up 12%"), " — see the ",
    link("dashboard", "https://example.com"), " or run ",
    code("make report"), " ", italic("locally"), ".",
])
```

Each span renders correctly per format (`**bold**` vs `<strong>`, etc.). Non-string items in the list (numbers, `None`) are coerced with `str()`.

### Nested styles

Text styles and the text of a link can contain other spans, or a list mixing them with strings:

```python
from reportsmith import bold, italic, link

s.paragraph([
    bold(link("Read the summary", "https://example.com")), " first. ",
    italic(["It takes ", bold("five"), " minutes."]),
])
```

This works for `bold()`, `italic()`, `strike()`, `sub()`, `sup()` and `link()`. A link can't contain another link, a `ref()` or a `footnote()` (`ValueError`), and `code()`, `math()` and `footnote()` hold plain text only. In PDF tables, a link's text has a single style.

### Strikethrough, subscript, superscript

```python
from reportsmith import strike, sub, sup

s.paragraph(["Price: ", strike("$49"), " $39"])
s.paragraph(["H", sub("2"), "O boils at 100 °C; area is 12 m", sup("2"), "."])
```

| Helper | Markdown | HTML | LaTeX |
| --- | --- | --- | --- |
| `strike()` | `~~text~~` | `<del>` | `\sout{}` (ulem) |
| `sub()` | `<sub>` | `<sub>` | `\textsubscript{}` |
| `sup()` | `<sup>` | `<sup>` | `\textsuperscript{}` |

Markdown has no syntax for sub/superscript, so the HTML tags are used; GitHub and most Markdown renderers display them. PDF renders all three natively.

### Footnotes

`footnote(text)` places a numbered marker where it appears, with `text` as the note. Footnotes are numbered in document order and work anywhere inline text does — paragraphs, list items, table cells, callouts, even section titles:

```python
from reportsmith import footnote

s.paragraph(["Revenue grew 21%", footnote("Excluding the APAC acquisition."), " year over year."])
```

- **Markdown:** GitHub-style `[^1]` markers, with the definitions collected at the end of the document.
- **HTML:** linked superscript markers and a numbered notes list at the end, each with a link back to its marker.
- **LaTeX:** `\footnote{...}` — real page-bottom footnotes. A footnote in a heading is kept out of the table of contents and PDF bookmarks.
- **PDF:** linked superscript markers and a "Notes" section after the content (endnotes). In table cells, where styles can't mix, the marker is a superscript digit (or `[1]` with the Latin-1 fallback font).

Footnotes never appear in table of contents entries or heading anchors.

### Markdown input

`markdown(text)` adds content written in Markdown, from a file, a database or a language model, to a report, a section or a callout:

```python
with report.section("Findings") as s:
    s.markdown("""
Uptime was **99.97%**, see the [status page](https://example.com).

## Incidents

| Service | Minutes |
|:--------|--------:|
| API     |      14 |

> [!WARNING]
> Certificate renewal is still manual.
""")
```

The text becomes ordinary elements, so it is exported to every format, numbered, and listed in the table of contents like the rest of the report. **Headings become nested sections** of wherever you add the text: in the example, "Incidents" is a subsection of "Findings". Only their relative levels matter, so the text can start at `#` or at `###`.

It reads headings, paragraphs, emphasis, strikethrough, links (inline, reference and bare URLs), images, code, quotes, nested lists, task lists, tables, rules, footnotes, [GitHub alerts](#callouts) and math (`$...$`, `$$...$$`). Dollar amounts such as "$5 to $10" are left alone; pass `math=False` if other dollar signs are taken for math.

Some things are simplified, because reports have no matching element:

- Quotes and list items hold text, so a code block, table or image inside one is placed after it. A numbered list then carries on counting.
- HTML tags are shown as text, except `<br>`, `<sub>` and `<sup>`. Comments are dropped.
- Links to anchors (`#section`) other than labels, and links with schemes other than `http`, `https`, `mailto`, `tel` and `ftp` (such as `javascript:`) keep only their text.
- An image within a line of text becomes a link to it, or its description if it is a local file.

**Captions, labels and references** are written as in Pandoc, with attributes in braces:

```markdown
Sales grew in every region ([@fig:sales]), at the cost shown in [@tbl:costs].

![Sales by region](sales.png){#fig:sales width=60%}

| Item  | EUR |
|:------|----:|
| Hosts | 120 |

Table: Costs {#tbl:costs}

$$ E = mc^2 $$ {#eq:energy}

## Every region {#sec:regions .landscape}
```

- `{...}` after an image on its own line makes it a numbered [figure](#figures), captioned with its title (`![alt](file "title")`) or else its description. `width` is a percentage of the text width. Without braces, an image isn't numbered.
- `Table: ...` or `: ...` below a table, or `Table: ...` above it, is its caption. `{.striped}` shades every other row.
- `#label` works on those, on `$$...$$` and on headings; `{.landscape}` makes a heading's section a [landscape](#landscape-sections) one.
- `[@label]` becomes "Figure 1", "Table 1", "Equation 1" or "Section 1", like [`ref()`](#numbering-and-cross-references). `[@a; @b]` refers to several, `[your text](#label)` uses your text, and `@label` works without brackets too. Labels are shared with the rest of the report: `ref("fig:sales")` works from Python, and a label set in Python can be used here if it starts with `fig:`, `tbl:`, `tab:`, `sec:` or `eq:`.
- `[@name]` stays as it is when nothing has that label, as it may be a citation, unless it starts with one of those prefixes: then it's an error.

Images can refer to local files, which PDF and Word exports embed, and math is passed to LaTeX as it is. For text you don't trust, check it for images and use `math=False`.

## Tables

```python
s.table(
    headers=["Region", "Revenue", "Change"],
    rows=[
        ["EMEA", "$1.2M", "+8%"],
        ["APAC", "$0.9M", "-2%"],
    ],
    caption="Revenue by region",              # optional; numbered "Table 1: ..."
    align=["left", "right", "right"],         # optional; per-column
    label="revenue",                          # optional; for ref("revenue")
)
```

- `align` entries are `"left"`, `"center"`, or `"right"`; the default is left for all columns.
- Every row must have the same number of cells as `headers` — a mismatch raises `ValueError` at construction time, not at render time.
- Cells accept inline formatting like any other text: `[["EMEA", bold("$1.2M")]]`.
- In Markdown, pipes in cell text are escaped and newlines inside a cell become `<br>` so the table stays valid.
- A captioned table is numbered — "Table 1: Revenue by region" — in every format; see [numbering and cross-references](#numbering-and-cross-references).

### Table styling

```python
from reportsmith import Cell

s.table(
    ["Region", "Revenue", "Growth", "Notes"],
    [
        ["EMEA", "$1.4M", Cell("+8%", color="green"), "Steady"],
        ["Americas", "$1.1M", Cell("-4%", color="red", bold=True), Cell("Behind plan", background="amber")],
    ],
    align=["left", "right", "right", "left"],
    widths=[2, 1, 1, 3],                       # relative column widths
    striped=True,                              # shade every other row
    footer=["Total", "$2.5M", Cell("+3%", color="green"), ""],
)
```

- **`widths`** — relative column widths, one per column (`[2, 1, 1, 3]` makes the last column three times as wide as the second). HTML uses `<col>` widths, LaTeX fixed-width columns that keep each column's alignment, PDF column widths. Markdown has no column widths.
- **`striped=True`** — shades every other body row (and, in PDF, the header) for readability.
- **`footer`** — a totals row below the body, one cell per column: bold and set apart by a rule (`<tfoot>` in HTML, a `\midrule` in LaTeX, a bold last row in Markdown). Never striped.
- **`Cell(content, color=None, background=None, bold=False)`** — a styled cell, usable in rows and the footer. Colours are `"red"`, `"green"`, `"amber"`, `"blue"`, `"gray"` (also `"grey"`) or hex values like `"#7c3aed"` / `"#eef"`. Named colours use a strong shade for text and a pale tint for backgrounds, and in HTML adapt to the dark theme (and print in their light shades); hex values are used as given in every theme. Markdown shows only `bold`. Header cells can't be styled. Cells can also be [merged](#merged-cells-and-grouped-headers).

For [tables from data](#tables-from-data), `styles` styles cells from their values — each function gets the raw value (before formatting) and returns `Cell` options or `None`:

```python
s.table_from_records(
    rows,
    formats={"growth": "{:+.0%}"},
    styles={"growth": lambda v: {"color": "red"} if v < 0 else {"color": "green"}},
    striped=True,
)
```

Missing values (`None`, NaN) aren't passed to style functions. `widths`, `striped` and `footer` work for data tables too.

### Merged cells and grouped headers

`Cell(..., colspan=2)` covers two columns and `Cell(..., rowspan=2)` two rows. Leave the cells it covers out of their rows, as in HTML. `header_groups` adds a row above the headers to group columns:

```python
s.table(
    ["Region", "Segment", "Q1", "Q2", "Q3", "Q4"],
    [
        [Cell("EMEA", rowspan=2), "Retail", 1.10, 1.15, 1.19, 1.24],
        ["Wholesale", Cell("Not reported", colspan=2), 0.47, 0.49],
    ],
    header_groups=["", "", Cell("First half", colspan=2), Cell("Second half", colspan=2)],
    footer=[Cell("Total", colspan=2), 1.10, 1.15, 1.66, 1.73],
)
```

Every row must fill the table's columns exactly, counting merged cells; anything else raises `ValueError`. A merged cell has the alignment of its first column, and groups are centred. Footer cells and groups can't have a `rowspan`. Markdown can't merge cells: there the text goes in the first one, the rest are empty, and a group's name is put before each header ("First half: Q1").

### Tables from data

Three helpers build a table straight from data, so you don't have to turn values into strings yourself:

```python
# A list of dicts: keys become headers (union of keys, first-seen order)
s.table_from_records([
    {"region": "EMEA", "revenue": 1_234_567.9, "growth": 0.08},
    {"region": "APAC", "revenue": 987_654.3, "growth": None},
])

# A CSV file path or open text file; the first row is the header
s.table_from_csv("sales.csv", delimiter=",", encoding="utf-8")

# A pandas DataFrame (pandas is optional — reportsmith never imports it)
s.table_from_dataframe(df, index=False)
```

All three accept the same options:

| Option | Effect |
| --- | --- |
| `columns=["growth", "region"]` | Select and order columns (second positional argument). Unknown names raise `ValueError`. |
| `headers={"revenue": "Revenue ($)"}` | Relabel columns: a mapping for some columns, or a list with one label per column. Labels may use inline formatting. |
| `formats="{:,.2f}"` | One format string or callable, applied to every **numeric** cell. |
| `formats={"revenue": "${:,.0f}", "growth": "{:+.1%}"}` | Per-column formats, applied to every value in that column; callables may return inline content, e.g. `{"region": bold}`. |
| `missing="—"` | Text for `None`, NaN, and pandas `NA`/`NaT` (default: empty cell). |
| `align=None` | Default: numeric columns are right-aligned, others left. Pass a list to override. |
| `caption="..."`, `label="..."` | Caption and cross-reference label, as for `table()`. |
| `widths=`, `striped=`, `footer=` | [Table styling](#table-styling), as for `table()`. |
| `styles={"growth": fn}` | Per-column functions from the raw value to `Cell` options (`{"color": "red"}`) or `None`. |

Values without a format are rendered with `str()`. Booleans count as text, not numbers.

**CSV specifics:** with `parse_numbers=True` (the default), a column whose values all look like numbers is converted to `int`/`float`, so formats and right-alignment apply. Conversion is per column, all or nothing: integers with leading zeros (IDs, ZIP codes like `00501`) and values with thousands separators stay text, and so does the rest of their column. Blank lines are skipped, short rows are padded with missing cells, a leading byte-order mark is dropped, and a row with too many fields raises `ValueError`. Pass `parse_numbers=False` to keep every value as text.

**DataFrame specifics:** `index=True` adds the index as the first column, headed by the index name. Any object with `columns` and `itertuples()` works.

The same constructors are available as `Table.from_records(...)`, `Table.from_csv(...)` and `Table.from_dataframe(...)` when you want a `Table` to pass to `add()`.

## Lists

```python
s.bullet_list(["First point", "Second point"])
s.numbered_list(["Step one", "Step two"])
```

Items accept inline formatting, and lists nest by placing a `ListElement` in the items:

```python
from reportsmith import ListElement

s.bullet_list([
    "Parent item",
    ListElement(["Child A", "Child B"], ordered=True),
    "Next parent item",
])
```

A nested list attaches to the item before it (indented in Markdown, placed inside the preceding `<li>` in HTML). In a numbered list, nested lists don't consume a number. `numbered_list(items, start=4)` counts from another number.

### Definition lists and task lists

```python
s.definition_list([
    ("API", "Application programming interface"),
    ("SLA", ["Service level agreement — see ", link("the policy", "https://example.com/sla")]),
])
s.definition_list({"MRR": "Monthly recurring revenue"})   # a mapping works too

s.task_list([
    (True, "Write the docs"),
    (False, ["Ship ", code("v1.0")]),
])
```

Terms, definitions and task text accept inline formatting. Each entry must be a pair — `(term, definition)` or `(done, text)` with a `bool` first — or `ValueError` is raised. Empty lists render nothing.

| Format | Definition list | Task list |
| --- | --- | --- |
| Markdown | `- **Term**: definition` (Markdown has no standard definition-list syntax; this reads well everywhere) | `- [x] Done` / `- [ ] To do` (GitHub task lists) |
| HTML | `<dl>` with `<dt>` / `<dd>` | A list of disabled checkboxes |
| LaTeX | `description` environment | `itemize` with ☒ / ☐ markers (`amssymb`) |
| PDF | Bold term, indented definition | Drawn checkboxes (independent of the font) |

## Code blocks, quotes, images, rules

```python
s.code("SELECT * FROM sales;", language="sql")   # fenced / <pre><code>
s.quote("Any sufficiently advanced report is indistinguishable from magic.")
s.image("chart.png", alt="Revenue chart", title="Q3 revenue")
s.horizontal_rule()
```

- `language` becomes the fence info string in Markdown and a `language-*` class in HTML (ready for highlight.js/Prism if you add one via custom CSS/raw HTML).
- If the code itself contains ` ``` `, the Markdown fence automatically widens so the block stays intact.

### Syntax highlighting

Code blocks can be coloured with [Pygments](https://pygments.org/), an optional extra:

```bash
pip install reportsmith[highlight]
```

```python
report.save_html("report.html", highlight=True)
report.save_pdf("report.pdf", highlight=True)
report.save_latex("report.tex", highlight=True)
report.save("report.html", highlight=True)     # save() passes it on
```

Highlighting is off unless you ask for it, so output doesn't change depending on whether Pygments happens to be installed; with `highlight=True` and no Pygments, an `ImportError` explains how to install it. A block is coloured when its `language` is one Pygments knows (`"python"`, `"sql"`, `"bash"`, `"yaml"`, ...); other blocks stay plain.

- **HTML** adds `<span>` tokens and their colours to the page's stylesheet — following the [theme](#customizing-the-html-output) (light colours in light mode and when printing, dark ones in dark mode). Token colours are added even when you pass your own `css`.
- **LaTeX** uses Pygments' `Verbatim` output inside the same frame as plain code blocks, with its `\PY` macros in the preamble. With `full_document=False`, add `pygments.formatters.LatexFormatter().get_style_defs()` to your own preamble.
- **PDF** colours tokens on the usual shaded background; long lines still wrap.
- Markdown is unchanged: renderers such as GitHub already highlight fenced code by its language.

### Page breaks

`page_break()` starts a new page: a new page in PDF (skipped when already at the top of a page, so it never leaves a blank one), `\clearpage` in LaTeX (which also places pending figures first), and a break when the HTML is printed. Markdown has no pages; it gets an invisible `<div style="break-after: page">` that takes effect when the Markdown is converted to HTML and printed.

## Figures

`figure(source, caption="", alt="", label="", width=None)` adds an image with an optional numbered caption. `source` can be:

- **an image file path** — referenced as-is in Markdown, HTML and LaTeX, embedded in PDF;
- **image bytes** — PNG, JPEG, GIF or SVG, detected from the content;
- **a plot** — a matplotlib figure, or any object with a matplotlib-style `savefig()` method (reportsmith never imports matplotlib itself).

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(6, 3))
ax.plot(months, revenue)

s.figure(fig, caption="Monthly revenue", label="revenue-chart", width=0.8)
s.figure("diagram.png", caption="System overview")
s.figure(png_bytes, alt="Logo", width=0.2)          # no caption: not numbered
```

`width` is a fraction of the text width (`0.5` = half); by default figures fill the width in PDF and are scaled down to fit elsewhere. `alt` defaults to the caption. `dpi=200` sets the resolution plots are rendered at.

Where generated images (plots and bytes) go depends on the format:

| Format | Generated images |
| --- | --- |
| HTML | Embedded as data URIs, so the page stays a single self-contained file. Plots are PNG. |
| Markdown | `save_markdown("report.md")` writes them to a `report_files/` folder next to the file and links them relatively. `to_markdown()` embeds them as data URIs, or writes them to `assets_dir=` if you pass one. |
| LaTeX | `save_latex("report.tex")` writes them to `report_files/`; plots are saved as vector PDF. `to_latex()` needs `assets_dir=` for them, and raises `ValueError` without it. SVG bytes can't be used (LaTeX can't include SVG). |
| PDF | Embedded directly. A missing file renders a `[Figure: ...]` placeholder. |

`image(src, alt, title)` still exists for simple unnumbered images, including remote `http(s)://` images, which figures don't accept.

### Numbering and cross-references

Figures and tables **with a caption** are numbered separately, in document order — "Figure 1", "Figure 2", "Table 1" — in every format; items without a caption aren't numbered. Give an item a `label` and refer to it from any text with `ref()`:

```python
from reportsmith import ref

s.paragraph(["Revenue grew 21% (", ref("revenue"), "); ", ref("revenue-chart", "the chart"), " shows the trend."])
s.table(headers, rows, caption="Revenue by region", label="revenue")
```

`ref("revenue")` renders as "Table 1" — a link in HTML, LaTeX and PDF, plain text in Markdown — and `ref(label, "custom text")` uses your wording instead. Sections can be labelled and referred to as well ("Section 2.1"; see [Section numbering](#section-numbering)). References may come before or after their target. Labels use letters, digits, `_`, `.`, `:` and `-`; a label needs a caption (only numbered items can be referred to), a duplicate label raises `ValueError`, and so does `ref()` to a label that doesn't exist.

In LaTeX, numbers come from LaTeX itself (`\caption`, `\label`, `\ref`), and plain `image()` captions are unnumbered (`\caption*`), so they match the other formats.

## Math

Write math in TeX: `math()` for inline math anywhere text is accepted, and `equation()` for a display equation. Use raw strings (`r"..."`) so backslashes stay as written.

```python
from reportsmith import math, ref

s.paragraph(["Utilization is ", ref("utilization"), ", and the queue is stable while ", math(r"\rho < 1"), "."])
s.equation(r"\rho = \frac{\lambda}{c\,\mu}", label="utilization")   # numbered (1)
s.equation(r"\sigma = \sqrt{\frac{1}{n}\sum_{i=1}^{n}(x_i - \bar{x})^2}")  # no label: unnumbered
s.table(["Quantity", "Symbol"], [["Arrival rate", [math(r"\lambda")]]])
```

A **labelled** equation is numbered "(1)", "(2)", ... in document order, and `ref()` refers to it as "Equation 1"; unlabelled equations aren't numbered. Labels share one namespace with sections, figures and tables.

| Format | Inline `math()` | `equation()` |
| --- | --- | --- |
| LaTeX | `\(...\)` (loads `amsmath`) | `\[...\]`, or an `equation` environment with `\label` when labelled |
| Markdown | `$...$` | `$$...$$`, with `\tag{n}` when numbered — GitHub, and MathJax/KaTeX-based sites, typeset both |
| HTML | `\(...\)` | `\[...\]` with `\tag{n}`; typeset by [MathJax](https://www.mathjax.org/) |
| PDF | Unicode text: `math(r"\alpha^2 \le \pi")` reads "α² ≤ π" | Typeset with matplotlib's mathtext when matplotlib is installed, including multi-line environments; otherwise centred Unicode text |
| Word | An editable Word equation | An editable Word equation, with "(n)" at the right margin when numbered |

- **HTML:** a full document that contains math loads MathJax 3 from the jsDelivr CDN (`reportsmith.renderers.html.MATHJAX_URL`), so math needs a network connection to display; offline, the TeX source shows instead. `to_html(mathjax="/static/mathjax/tex-chtml.js")` loads another (e.g. self-hosted) MathJax build, and `mathjax=False` leaves the script out — as does `full_document=False`, where the page you embed the report in must load MathJax. Only `\(...\)` and `\[...\]` are read as math, so dollar signs in ordinary text are left alone.
- **HTML offline:** `to_html(mathjax="embed")` puts MathJax itself into the page, so its math displays with no network connection — for files sent by email, archived, or opened on an intranet. It embeds MathJax's SVG build (`reportsmith.renderers.html.MATHJAX_SVG_URL`), which draws math as SVG and needs no web fonts; it is downloaded the first time and then cached (in `%LOCALAPPDATA%\reportsmith`, `~/Library/Caches/reportsmith` or `~/.cache/reportsmith`; set `REPORTSMITH_CACHE` to choose), and adds about 2 MB to each page. `mathjax=Path("tex-svg.js")` embeds a MathJax build you already have instead, with no download.
- **PDF:** mathtext covers most TeX math — fractions, roots, sums and integrals with limits, Greek letters, accents. Multi-line environments — `aligned` / `align` / `split`, `cases`, `matrix` / `pmatrix` / `bmatrix` / `Bmatrix` / `vmatrix` / `Vmatrix`, `array`, `gathered` — and bare `\\` line breaks are typeset cell by cell and assembled, with delimiters drawn to their height; they may stand inside a larger expression (`A = \begin{pmatrix}...\end{pmatrix}`). TeX mathtext can't parse (and everything without matplotlib) falls back to a Unicode approximation. Inline math is always Unicode text; with the PDF core fonts (no Unicode font found or `fonts=()`), symbols outside Latin-1 are spelled out ("alpha <= pi").
- **Word:** math becomes native, editable Word equations (Office Math), converted from the TeX: fractions, roots, scripts, big operators with limits, `\left`/`\right` delimiters, accents, functions, `\text`, `\mathbb` and the other font commands, and the environments above. Word, LibreOffice and Google Docs show them as equations.
- **Bookmarks and tables of contents** show math in a heading as Unicode text (PDF, HTML, Markdown) or as the source without its markup (LaTeX's PDF bookmarks).
- The TeX is passed through as written, unescaped, to LaTeX, Markdown and MathJax — so it must be valid TeX.

## Callouts

`callout(kind, content=None, title="")` adds a highlighted box for notes, tips and warnings. There are five kinds, matching GitHub's alerts: `"note"`, `"tip"`, `"important"`, `"warning"` and `"caution"`.

```python
report.callout("note", "Figures are unaudited.")
report.callout("tip", ["Run ", code("make report"), " to regenerate."], title="Pro tip")

# Several blocks: use it like a section
with report.callout("warning", title="Breaking change") as c:
    c.paragraph("The v1 API is removed on 1 March:")
    c.bullet_list(["/v1/orders", "/v1/invoices"])
    c.code("curl https://api.example.com/v2/orders", language="bash")
```

`content`, if given, becomes the callout's first paragraph. `callout()` returns the new callout (not the container), so more content can be added — paragraphs, lists, code, tables, images, headings, even nested callouts. Sections and tables of contents aren't allowed inside a callout (they raise `TypeError`), so callouts never change the document outline; headings inside one stay out of the table of contents.

The title defaults to the kind's label in the report's language ("Warning"; "Ostrzeżenie" with `language="pl"` — see [Language and labels](#language-and-labels)). Rendering:

| Format | Output |
| --- | --- |
| Markdown | A GitHub alert: `> [!WARNING]` followed by the content. Alerts have no custom titles, so a `title` becomes a bold first line. Other Markdown viewers show a block quote. |
| HTML | `<div class="callout callout-warning">` with a coloured left border and title, styled for light and dark mode by the default stylesheet. |
| LaTeX | A coloured `tcolorbox` that can break across pages. |
| PDF | A coloured bar and title; the bar continues across page breaks. |

## Table of contents

`toc(title=None, depth=3)` adds a table of contents (titled "Contents", or its translation — see [Language and labels](#language-and-labels)) listing every section and explicit heading in the report, in document order. It always covers the whole report, so it can go anywhere — usually right after creating the report:

```python
report = Report("Q3 Sales Report")
report.toc()                       # or report.toc(title="In this report", depth=1)

with report.section("Overview") as s:        # depth 1
    with s.section("By region") as r:        # depth 2
        r.section("EMEA")                    # depth 3
```

`depth` (1–5) controls how many levels are listed: `1` lists only top-level sections, `2` adds their subsections, and so on. Pass `title=""` to omit the title line.

How each format renders it:

| Format | Output |
| --- | --- |
| Markdown | A bold title and a nested bullet list of links to GitHub-style heading anchors (`#overview`, repeated titles get `-1`, `-2`, …) |
| HTML | A `<nav class="toc">` with nested links; headings get matching `id` attributes (only when the report has a TOC). Styled by the default stylesheet. |
| LaTeX | `\tableofcontents` with `tocdepth` set to `depth`. Compile twice so LaTeX can fill it in. |
| PDF | Clickable entries with right-aligned page numbers; long titles are truncated with an ellipsis. |

Entries use the plain text of each title in Markdown and PDF; HTML keeps inline formatting such as bold. In PDF only the first TOC in a report is rendered (an fpdf2 limitation), and content after it starts on a new page.

### Lists of figures and tables

`list_of_figures(title=None)` and `list_of_tables(title=None)` list every figure or table [with a caption](#numbering-and-cross-references), usually after the table of contents:

```python
report.toc()
report.list_of_figures()
report.list_of_tables()
```

They link to each item in HTML, PDF, LaTeX and Word, and show page numbers in the last three. Word fills those in when it opens the file; in LaTeX, compile twice. The titles are in the report's language; pass `title="..."` to use your own, or `""` for none. A list with nothing in it is left out.

## Raw passthrough content

`raw(content, format=...)` injects verbatim content into one or both outputs — the escape hatch for anything the element set doesn't cover:

```python
report.raw("<details><summary>More</summary>…</details>", format="html")
report.raw("[TOC]", format="markdown")   # e.g. a marker your MD pipeline expands
report.raw("\\newpage", format="latex")  # LaTeX export only
report.raw("---", format="both")         # default: emitted in Markdown and HTML
```

Content with a non-matching format is silently skipped, so a single report definition can carry format-specific extras for every export. `"both"` means Markdown and HTML only — LaTeX only receives `format="latex"` content, and PDF skips raw content entirely.

## Exporting

```python
markdown_text = report.to_markdown()
html_text     = report.to_html()

report.save_markdown("report.md")     # writes UTF-8, returns the Path
report.save_html("report.html")

report.save_docx("report.docx")       # Word; no extra packages needed

report.save("report.pdf")             # format from the extension
report.save("report.html", full_document=False)   # options go to save_html()
```

### Page headers, footers and numbers

PDF, LaTeX and printed HTML get running headers and footers from the report:

```python
report = Report(
    "Q3 Sales Report",
    date="2026-11-03",
    header=("{title}", "", "{date}"),                 # (left, centre, right)
    footer=("", "Page {page} of {pages}", "Confidential"),
)
```

Each is a string (centred) or a `(left, centre, right)` tuple. Placeholders: `{page}`, `{pages}` (the total), `{title}`, `{subtitle}`, `{author}` and `{date}`; write `{{` / `}}` for literal braces. An unknown placeholder raises `ValueError` when the report is created.

- **Defaults:** no header, and a centred page number as the footer — `footer="{page}"`. Pass `footer=None` for no page numbers.
- **The first page** shows the footer but not the header, since the title block is there. With a [cover page](#cover-page), the first page has neither, and the header starts on page 2.
- **PDF:** drawn in small muted text in the page margins.
- **LaTeX:** set up with `fancyhdr`, and `lastpage` for `{pages}`. The first page uses the `plain` style (footer only).
- **HTML:** `@page` margin boxes in the stylesheet, used when the page is printed or saved as PDF from the browser. Chromium-based browsers (Chrome, Edge) and paged-media tools such as WeasyPrint, Paged.js and Prince support them; Firefox and Safari currently print without them. `reportsmith.renderers.html.page_css(report)` returns just these rules.
- **Markdown** has no pages, so it is unaffected.

`to_html()` / `save_html()` also take `theme=` and `highlight=` (see [Customizing the HTML output](#customizing-the-html-output) and [Syntax highlighting](#syntax-highlighting)); `to_markdown()` / `save_markdown()` take `front_matter=` (see [Metadata](#metadata)).

`save(path, **options)` picks the format from the file extension — `.md` / `.markdown`, `.html` / `.htm`, `.tex`, `.pdf`, `.docx` (case-insensitive) — and passes any options to the matching `save_*` method. Other extensions raise `ValueError`.

Generated figure images are embedded in HTML; `save_markdown()` writes them into a `report_files/` folder next to the file (see [Figures](#figures)).

`to_html()` / `save_html()` options:

- `full_document=False` returns only the body markup (`<h1>…` onward, no `<html>`, `<head>`, or CSS) — useful for embedding the report into an existing page or template.
- `css="..."` replaces the built-in stylesheet in the full document.

The renderers can also be used directly (e.g. to render a bare `Section`-free element tree or to subclass):

```python
from reportsmith import MarkdownRenderer, HtmlRenderer

MarkdownRenderer().render(report)
HtmlRenderer(full_document=False).render(report)
```

## Exporting to LaTeX

LaTeX export needs no extra dependencies — it produces `.tex` source that you compile with your own TeX distribution:

```python
latex_text = report.to_latex()
report.save_latex("report.tex")
```

```bash
pdflatex report.tex
```

The document compiles with pdfLaTeX, XeLaTeX, or LuaLaTeX. It uses the `article` class with a `\maketitle` title block (subtitle under the title, author, date), `booktabs` tables via `longtable` (they break across pages and repeat the header), framed `fancyvrb` code blocks, `hyperref` links, and PDF bookmarks from sections. Run the compiler twice if a long table's column widths look off — `longtable` settles widths on the second pass.

Options (on `to_latex()`, `save_latex()`, and `LatexRenderer`):

- `full_document=False` returns only the body (sections onward — no preamble, title block, or `\begin{document}`), ready to `\input` into your own document. Your document then needs the packages listed in `reportsmith.renderers.latex.DEFAULT_PREAMBLE`, `pdflscape` for [landscape sections](#landscape-sections), `multirow` for cells with a `rowspan`, and the `rscallout` environment and `rs*` colours defined there if the report contains callouts.
- `document_class="report"` / `class_options="12pt,letterpaper"` change the `\documentclass` line.
- `preamble="..."` is appended after the built-in preamble, e.g. `preamble="\\usepackage{siunitx}"` or `\\renewcommand` tweaks.
- `numbered=True` numbers sections (three levels, LaTeX's default); by default they are unnumbered (but still bookmarked). `Report(section_numbers=...)` does the same in every format and takes precedence.
- `assets_dir=...` (on `to_latex()` and `LatexRenderer`): where to write figures made from plots or image bytes. `save_latex()` uses a `<name>_files/` folder automatically.

Details and limitations:

- **Section depth** maps to `\section`, `\subsection`, `\subsubsection`, `\paragraph`, `\subparagraph`.
- **Images** are embedded with `\includegraphics` in a figure (the title, or else the alt text, becomes an unnumbered caption) and scaled down to the text width if needed. Paths are resolved relative to where you compile, and a missing file is a compile error. `http(s)://` images can't be embedded, so they render as a link instead.
- **Lists** nest at most four levels deep (a LaTeX limit). Empty lists are omitted.
- **Multi-line table cells** are rendered as stacked lines within the cell.

## Exporting to PDF

PDF export is an optional extra built on [fpdf2](https://py-pdf.github.io/fpdf2/):

```bash
pip install reportsmith[pdf]
```

```python
pdf_bytes = report.to_pdf()          # bytes
report.save_pdf("report.pdf")        # write to file
```

The PDF is an A4 document (or the size you set with [`page=`](#page-setup)) styled to match the HTML export: a title/metadata block, section headings sized by nesting depth, shaded code blocks, bordered tables with per-column alignment and captions, clickable links, and embedded images. Sections also become PDF **bookmarks** (the outline sidebar in PDF viewers).

Details and limitations:

- **Fonts and Unicode.** PDF core fonts only cover Latin-1, so the renderer auto-detects a Unicode-capable system family (Arial/Segoe UI on Windows, DejaVu on Linux, Arial on macOS — plus Consolas/DejaVu Mono for code) and embeds it. If none is found, it falls back to Helvetica/Courier and replaces unsupported characters with `?` instead of crashing. To control the typeface, pass explicit `(regular, bold, italic, bold-italic)` TTF paths:

  ```python
  report.save_pdf("report.pdf", fonts=(
      "fonts/MyFont-Regular.ttf", "fonts/MyFont-Bold.ttf",
      "fonts/MyFont-Italic.ttf", "fonts/MyFont-BoldItalic.ttf",
  ))
  ```

- **Table cells** keep bold, italic, strikethrough and clickable links. Code spans and cross-references show as plain text there (cells can't switch fonts or hold internal links), and digit sub/superscripts use Unicode characters such as m² when the font has them.
- **Missing images** render as an `[Image: alt]` (or `[Figure: ...]`) placeholder instead of failing the export.
- **`raw(...)` content is skipped** — Markdown/HTML/LaTeX passthrough has no meaning in PDF.
- Without fpdf2 installed, `to_pdf()` raises `ImportError` with the install hint; the rest of the library is unaffected.

## Exporting to Word

```python
report.save_docx("report.docx")          # or report.save("report.docx")
data = report.to_docx(highlight=True)    # bytes; highlight needs the highlight extra
```

Word export needs no extra packages: reportsmith writes the `.docx` (Office Open XML) itself. The file opens in Microsoft Word, LibreOffice, Google Docs and Pages, and is meant to be edited further:

- **Headings** use Word's built-in Heading 1–6 styles, so the navigation pane, outline view and Word's own tables of contents work. Every style (Normal, Title, Quote, Code, Caption, List Paragraph, ...) is a named style you can restyle in Word.
- **Table of contents:** a real Word TOC field, prefilled with linked entries. The file asks Word to update fields when opened (Word shows a prompt), which adds the page numbers; LibreOffice and Google Docs show the entries as written.
- **Footnotes** are real Word footnotes at the bottom of the page.
- **Lists** are Word numbered and bulleted lists (each list restarts at 1); definition lists are a bold term with an indented definition, and task lists use ☑ / ☐.
- **Tables** repeat their header row on every page and keep rows together; `widths`, `striped`, `footer` and cell colours carry over. Captions follow tables and figures ("Table 1: ...").
- **Figures** are embedded pictures (PNG, JPEG, GIF). SVG figures are embedded as SVG, and plots as SVG with a PNG copy: Word 2016 and later show the vector image, older readers the bitmap (for an SVG you supplied, a plain grey box of the right size, since reportsmith doesn't rasterize SVG). A missing file becomes a `[Figure: ...]` placeholder; a remote `image()` becomes a link.
- **Cross-references** (`ref()`) and the TOC are internal links to bookmarks.
- **Math:** inline and display math are editable Word equations, converted from the TeX (see [Math](#math)). A numbered equation sits in a borderless three-column table, centred with "(n)" at the right margin, so Word keeps it in display style.
- **Callouts** are one-cell tables with a coloured bar and a pale background.
- **Headers and footers** use Word's PAGE and NUMPAGES fields; the first page gets the footer but not the header. A cover is its own section, centred on the page, with neither; its note goes in the cover's own footer, at the foot of the page.
- **Metadata** (title, author, description, keywords, language) goes into the document properties, and the language into the default text language (spelling and hyphenation).
- **`raw(...)` content is skipped**, as in PDF.

By default the page is A4 with 2 cm margins and the body font is Calibri 11 pt; change them with [`page=`](#page-setup) and [`theme=`](#themes), or restyle in Word (Design / Styles) or with python-docx afterwards.

## Command line

`reportsmith build` turns a Markdown file into a report. The output's extension picks the format, and `-o` can be repeated:

```bash
reportsmith build report.md -o report.pdf
```

```bash
reportsmith build report.md -o report.pdf -o report.html -o report.docx --toc --page letter
```

`python -m reportsmith build ...` does the same, and `-` as the input reads standard input. PDF needs the `pdf` extra, as in Python. The Markdown is read as described in [Markdown input](#markdown-input).

**Settings** come from options, or from front matter: a block of `key: value` lines between two `---` lines at the top of the file. Options win over front matter.

```markdown
---
title: Reliability Review
author: Platform Team
date: October 2026
toc: true
page: letter
margins: [18, 25]
footer: ["", "", "{page} / {pages}"]
accent: "#0f766e"
---

Uptime was **99.97%** this quarter.
```

| Option | Front matter | Sets |
| --- | --- | --- |
| `--title`, `--subtitle`, `--author` | `title`, `subtitle`, `author` | The title block |
| `--date` | `date` | The date, shown as given; `today` for today's. Left out unless given. |
| `--lang` | `lang` | The [language of labels](#language-and-labels) |
| | `description`, `keywords` | [Metadata](#metadata) |
| `--toc`, `--cover` | `toc`, `cover` | A table of contents; a cover page |
| `--list-of-figures`, `--list-of-tables` | `list_of_figures`, `list_of_tables` | [Lists of figures and tables](#lists-of-figures-and-tables) |
| `--section-numbers` | `section_numbers` | Section numbering; front matter may give a depth, 1–5 |
| `--header`, `--footer` | `header`, `footer` | [Running header and footer](#page-headers-footers-and-numbers); front matter may give a `[left, centre, right]` list |
| `--page`, `--landscape`, `--margins` | `page`, `landscape`, `margins` | [Page setup](#page-setup): a size name or `200x150`; margins like `20` or `18,25` |
| `--accent`, `--heading-color`, `--font`, `--mono-font` | `accent`, `heading_color`, `font`, `mono_font` | The [theme](#themes) |
| `--highlight` | `highlight` | [Syntax highlighting](#syntax-highlighting) |
| `--html-theme` | `html_theme` | `auto`, `light` or `dark` HTML |
| `--no-math` | `math: false` | Dollar signs as plain text |

Yes/no options have an opposite, such as `--no-toc`, to override front matter. Other front matter keys are ignored. Only simple YAML is read: text, numbers, `true` / `false` and lists. Put quotes around values that start with `#`, such as colours.

**The title** is the `title` setting, or else the document's `#` heading if it starts with one and has no other, or else the file name.

**Image paths** are relative to the Markdown file. PDF and Word embed the images; HTML, Markdown and LaTeX files refer to them where they are. A missing image gives a warning.

The command exits with status 0, 1 if the report couldn't be built, or 2 for wrong usage.

## Customizing the HTML output

The default stylesheet comes in three colour **themes**:

```python
report.save_html("report.html")                  # theme="auto": follows the reader's light/dark setting
report.save_html("report.html", theme="light")   # always light
report.save_html("report.html", theme="dark")    # always dark
```

It also includes a **print stylesheet**: printing (or "Save as PDF" from a browser) always uses the light colours, avoids splitting figures, tables, code blocks, and callouts across pages, keeps headings with the text after them, honours `page_break()`, and prints the address after each external link.

All colours are CSS variables (`--text`, `--muted`, `--border`, `--accent`, `--code-bg`, `--bg`, and the callout colours `--note`, `--tip`, `--important`, `--warning`, `--caution`). `reportsmith.renderers.html.theme_css(theme)` returns the stylesheet for a theme, and `DEFAULT_CSS` is the `"auto"` one. `theme_css("auto", report.theme)` adds the report's [colours and fonts](#themes). To tweak rather than replace it, extend it:

```python
from reportsmith.renderers.html import DEFAULT_CSS

report.save_html("report.html", css=DEFAULT_CSS + """
:root { --accent: #b91c1c; }
h1 { text-transform: uppercase; }
""")
```

## Escaping and safety

All user text is escaped for the target format automatically:

- **HTML**: `<`, `>`, `&` in text and quotes in attributes are entity-escaped, including inside code blocks, table cells, link hrefs, image attributes, and the document `<title>`. Untrusted strings placed in normal elements cannot inject markup.
- **Markdown**: pipes in table cells are escaped; code fences widen when the source contains a fence.
- **LaTeX**: `\ & % $ # _ { } ~ ^` and square brackets are escaped in all text, metadata, and captions; link targets are escaped for `\href`; code blocks escape only `\ { }`, so source containing `\end{Verbatim}` can't break out.

The one deliberate exception is `raw(...)`, which is emitted verbatim — only pass trusted content to it.

## Error handling

Invalid input fails fast with `ValueError` at construction time:

- heading level outside 1–6
- table row width not matching the header count
- unknown `align` value or wrong `align` length
- unknown `raw` format
- a definition-list entry that isn't a `(term, definition)` pair, or a task that isn't a `(done, text)` pair with a `bool` first
- figure source that isn't a path, image bytes or plot; invalid `width`; invalid label, or a label without a caption

Duplicate labels and `ref()` to an unknown label raise `ValueError` when the report is rendered.

Rendering an element type the renderer doesn't know raises `TypeError` (relevant only if you define custom `Element` subclasses).
