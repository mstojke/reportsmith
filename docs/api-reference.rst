===========================
reportsmith — API Reference
===========================

Terse signature-level reference. For a walkthrough with examples, see the
:doc:`user-guide`.

Everything documented here is importable from the top-level package:

.. code-block:: python

   from reportsmith import (
       Report, Cover, Page, Theme, Section,
       Heading, Paragraph, Quote, CodeBlock, ListElement, DefinitionList,
       TaskList, PageBreak, Table, Image,
       HorizontalRule, Raw, TableOfContents, Callout, Figure, Cell, Equation,
       Inline, bold, italic, code, link, strike, sub, sup, math, footnote, ref,
       MarkdownRenderer, HtmlRenderer, LatexRenderer, PdfRenderer, DocxRenderer,
   )

Type aliases
============

.. py:data:: TextLike

   Accepted anywhere inline text is expected: a :class:`str`, an
   :class:`Inline` span, or a sequence mixing both. Non-string sequence
   items are coerced with ``str()``.

Report
======

.. py:class:: Report(title, author="", date=None, subtitle="", description="", keywords=(), language="en", header=None, footer="{page}", section_numbers=False, cover=False, labels=None, page=None, theme=None)

   Top-level container.

   :param str title: Report title; renders as the single ``h1``.
   :param str author: Optional author line.
   :param date: Defaults to today in ISO format. :class:`datetime.date` and
      :class:`datetime.datetime` objects are converted via ``.isoformat()``;
      pass ``""`` to suppress the date line.
   :type date: str | datetime.date | datetime.datetime | None
   :param str subtitle: Optional subtitle line.
   :param str description: Document description: HTML ``<meta
      name="description">``, PDF subject, LaTeX ``pdfsubject``, Markdown
      front matter.
   :param keywords: Sequence of strings: HTML ``<meta name="keywords">``,
      PDF keywords, LaTeX ``pdfkeywords``, Markdown front matter.
   :param str language: Language tag: HTML ``lang``, PDF language, LaTeX
      ``pdflang``, Markdown front matter ``lang``. Also picks the built-in
      labels ("Figure", "Contents", "Note", ...): ``cs``, ``de``, ``en``,
      ``es``, ``fr``, ``it``, ``nl``, ``pl``, ``pt`` and ``sv`` are
      included (by primary subtag); others use English.
   :param labels: Mapping overriding single labels, e.g. ``{"figure":
      "Fig."}``. Keys: ``figure``, ``table``, ``equation``, ``section``,
      ``contents``, ``notes``, ``author``, ``date``, ``note``, ``tip``,
      ``important``, ``warning``, ``caution``, ``image``, ``logo``,
      ``back_to_reference``. Unknown keys raise ``ValueError``; non-string
      values ``TypeError``. See ``reportsmith.labels``.
   :param header: Running header for PDF, LaTeX and printed HTML: a string
      (centred) or a ``(left, centre, right)`` tuple, with ``{page}``,
      ``{pages}``, ``{title}``, ``{subtitle}``, ``{author}`` and ``{date}``
      placeholders. Not shown on the first page.
   :param footer: Running footer, same form; default ``"{page}"`` (a centred
      page number). ``None`` for none.
   :param section_numbers: ``True`` numbers sections and headings three
      levels deep ("1", "1.1", "1.1.1") in every format; an int 1–5 sets the
      depth; ``False`` (default) leaves them unnumbered.
   :param cover: ``True`` for a cover page with the title, subtitle, author
      and date, or a :class:`Cover`; ``False`` / ``None`` (default) for the
      usual title block. Also settable later as ``report.cover``.
   :param page: Paper size, orientation and margins: a :class:`Page`, or a
      size name such as ``"letter"``. Also settable as ``report.page``.
   :param theme: A :class:`Theme` with the colours and fonts for every
      format. Also settable as ``report.theme``.
   :raises TypeError: if *keywords* is a single string, or *cover*, *page* or
      *theme* has the wrong type.
   :raises ValueError: for an invalid header/footer template or numbering
      depth.

   Inherits the full builder API from :class:`Container` and adds the
   export methods below.

   .. py:method:: to_markdown(assets_dir=None, front_matter=False) -> str

      Render the report as GitHub-flavored Markdown. Figures made from plots
      or image bytes are embedded as data URIs, or written as files into
      *assets_dir* when given. ``front_matter=True`` starts the document
      with a YAML block of the report's metadata.

   .. py:method:: to_html(full_document=True, css=None, theme="auto", highlight=False, mathjax=True) -> str

      Render the report as HTML: a full standalone page with embedded CSS,
      or just the body markup when ``full_document=False``. ``css`` replaces
      the default stylesheet; ``theme`` (``"auto"``, ``"light"``,
      ``"dark"``) chooses its colours.
      ``highlight=True`` colours code blocks with Pygments (``pip install
      reportsmith[highlight]``); see :ref:`highlighting`.
      A full document containing math loads MathJax
      (``reportsmith.renderers.html.MATHJAX_URL``) to typeset it;
      ``mathjax`` may be the URL of another MathJax build, or ``False`` to
      leave the script out. For pages that show math offline,
      ``mathjax="embed"`` embeds MathJax's SVG build (downloaded once, then
      cached; about 2 MB per page) and a :class:`pathlib.Path` embeds a
      local MathJax build. :meth:`save_html` takes the same options.

   .. py:method:: save_markdown(path, front_matter=False) -> pathlib.Path

      Write UTF-8 Markdown to *path* and return it. Figures made from plots
      or image bytes are written to a ``<name>_files/`` folder next to it
      and linked relatively.

   .. py:method:: save_html(path, full_document=True, css=None, theme="auto", highlight=False) -> pathlib.Path

      Write UTF-8 HTML to *path* and return it.

   .. py:method:: to_latex(full_document=True, document_class="article", class_options="11pt,a4paper", preamble="", numbered=False, assets_dir=None, highlight=False) -> str

      Render the report as LaTeX source. See :class:`LatexRenderer` for the
      parameters. *assets_dir* is required when the report has figures made
      from plots or image bytes.
      ``highlight=True`` colours code blocks with Pygments (``pip install
      reportsmith[highlight]``); see :ref:`highlighting`.

   .. py:method:: save_latex(path, full_document=True, document_class="article", class_options="11pt,a4paper", preamble="", numbered=False, highlight=False) -> pathlib.Path

      Write UTF-8 LaTeX to *path* and return it. Figures made from plots or
      image bytes are written to a ``<name>_files/`` folder next to it
      (plots as vector PDF).

   .. py:method:: to_pdf(fonts=None, mono_fonts=None, highlight=False) -> bytes

      Render the report as PDF bytes. Requires the optional ``fpdf2``
      dependency (``pip install reportsmith[pdf]``); raises
      :class:`ImportError` with an install hint otherwise. See
      :class:`PdfRenderer` for the font parameters.
      ``highlight=True`` colours code blocks with Pygments (``pip install
      reportsmith[highlight]``); see :ref:`highlighting`.

   .. py:method:: save_pdf(path, fonts=None, mono_fonts=None, highlight=False) -> pathlib.Path

      Write the PDF export to *path* and return it (requires ``fpdf2``).

   .. py:method:: to_docx(highlight=False) -> bytes

      Render the report as a Word document (``.docx``), with no extra
      packages. ``highlight=True`` colours code blocks with Pygments. See
      :class:`DocxRenderer`.

   .. py:method:: save_docx(path, highlight=False) -> pathlib.Path

      Write the Word export to *path* and return it.

   .. py:method:: save(path, **options) -> pathlib.Path

      Write the report in the format given by *path*'s extension:
      ``.md`` / ``.markdown`` (:meth:`save_markdown`), ``.html`` / ``.htm``
      (:meth:`save_html`), ``.tex`` (:meth:`save_latex`), ``.pdf``
      (:meth:`save_pdf`) or ``.docx`` (:meth:`save_docx`), case-insensitively. *options* are passed to that
      method.

      :raises ValueError: for any other extension.

.. py:class:: Cover(logo=None, logo_width=0.3, organization="", note="")

   A cover page for :class:`Report` (``Report(cover=Cover(...))``). It
   replaces the title block and fills the first page, which has no running
   header or footer; content starts on page 2 (PDF, LaTeX, printed HTML).

   :param logo: An image at the top: a file path, image bytes (PNG, JPEG,
      GIF or SVG), or a plot with ``savefig()``, as for :meth:`Container.figure`.
   :param float logo_width: The logo's width as a fraction (0, 1] of the
      text width.
   :param str organization: A name shown under the logo.
   :param str note: Small print at the foot of the page, e.g.
      "Confidential".
   :raises ValueError: if *logo_width* is outside (0, 1].
   :raises TypeError: for an unsupported *logo* source.

.. py:class:: Page(size="a4", orientation=None, margins=None)

   Page setup for :class:`Report`, used by PDF, Word, LaTeX and printed HTML.
   Frozen dataclass.

   :param size: ``"a3"``, ``"a4"``, ``"a5"``, ``"letter"``, ``"legal"``,
      ``"tabloid"``, or ``(width, height)`` in millimetres.
   :param orientation: ``"portrait"`` or ``"landscape"``. ``None`` is
      portrait for named sizes, and leaves a ``(width, height)`` as it is.
   :param margins: Millimetres: one number, ``(vertical, horizontal)`` or
      ``(top, right, bottom, left)``. ``None`` keeps each format's default.
   :raises ValueError: for an unknown size or orientation, or margins that
      leave less than 40 mm for content.
   :raises TypeError: for sizes or margins that aren't numbers.

   ``width``, ``height`` and ``dimensions`` give the size in millimetres with
   the orientation applied.

.. py:class:: Theme(accent=None, heading_color=None, font=None, mono_font=None)

   Colours and fonts for :class:`Report`, used by HTML, LaTeX, PDF and Word.
   Frozen dataclass; ``None`` keeps a format's default.

   :param accent: Colour of links and the cover's rule: a hex value or a
      :class:`Cell` colour name.
   :param heading_color: Colour of the title and headings.
   :param font: Font family name for text. PDF export embeds the installed
      TrueType font, or warns (``UserWarning``) and uses a default.
   :param mono_font: Font family name for code.
   :raises ValueError: for an invalid colour or font name.

Container (builder API)
=======================

.. py:class:: Container

   Mixin shared by :class:`Report` and :class:`Section`. Every method
   appends an element and returns the container, so calls chain.
   :class:`Report` sits at heading level 1; each nested :class:`Section` is
   one level deeper (capped at 6).

   .. py:attribute:: children
      :type: list[Element]

      The elements added so far, in order.

   .. py:method:: section(title, label="", landscape=False) -> Section

      Add a nested :class:`Section`. Returns the *new* section (not the
      container), usable as a context manager. *label* lets :func:`ref`
      refer to it. ``landscape=True`` puts it on landscape pages.

   .. py:method:: heading(content, level=None) -> Container

      Add a :class:`Heading`; ``level`` defaults to container depth + 1
      (capped at 6).

   .. py:method:: paragraph(content) -> Container

      Add a :class:`Paragraph`.

   .. py:method:: quote(content) -> Container

      Add a :class:`Quote`.

   .. py:method:: code(source, language="") -> Container

      Add a :class:`CodeBlock`.

   .. py:method:: equation(tex, label="") -> Container

      Add a display :class:`Equation` written in TeX (no ``$``
      delimiters). A *label* numbers it "(1)", "(2)", ... and makes it
      referable with :func:`ref` ("Equation 1").

   .. py:method:: bullet_list(items) -> Container

      Add a :class:`ListElement` with ``ordered=False``.

   .. py:method:: numbered_list(items, start=1) -> Container

      Add a :class:`ListElement` with ``ordered=True``, counting from
      *start*.

   .. py:method:: definition_list(items) -> Container

      Add a :class:`DefinitionList`.

   .. py:method:: task_list(items) -> Container

      Add a :class:`TaskList`.

   .. py:method:: page_break() -> Container

      Add a :class:`PageBreak`.

   .. py:method:: table(headers, rows, caption="", align=None, label="", widths=None, striped=False, footer=None, header_groups=None) -> Container

      Add a :class:`Table`.

   .. py:method:: table_from_records(records, columns=None, **options) -> Container
   .. py:method:: table_from_csv(source, columns=None, **options) -> Container
   .. py:method:: table_from_dataframe(df, columns=None, **options) -> Container

      Add a :class:`Table` built with :meth:`Table.from_records`,
      :meth:`Table.from_csv` or :meth:`Table.from_dataframe`; ``options``
      are passed through.

   .. py:method:: figure(source, caption="", alt="", label="", width=None, dpi=200) -> Container

      Add a :class:`Figure`.

   .. py:method:: image(src, alt="", title="") -> Container

      Add an :class:`Image`.

   .. py:method:: horizontal_rule() -> Container

      Add a :class:`HorizontalRule`.

   .. py:method:: raw(content, format="both") -> Container

      Add a :class:`Raw` passthrough block.

   .. py:method:: markdown(text, math=True) -> Container

      Add content written in Markdown (CommonMark's everyday syntax, with
      GitHub's tables, task lists, strikethrough, alerts, footnotes and
      math). Headings become nested sections, or plain headings in a callout.
      HTML tags are shown as text. ``math=False`` keeps dollar signs as text.
      Captions, labels and references follow Pandoc:
      ``![Sales](sales.png){#fig:sales}``, ``Table: Costs {#tbl:costs}``,
      ``[@fig:sales]``.

      :raises TypeError: if *text* is not a string.

   .. py:method:: toc(title=None, depth=3) -> Container

      Add a :class:`TableOfContents` for the whole report.

   .. py:method:: list_of_figures(title=None) -> Container
   .. py:method:: list_of_tables(title=None) -> Container

      Add a :class:`CaptionList` of the report's figures or tables.

   .. py:method:: callout(kind="note", content=None, title="") -> Callout

      Add a :class:`Callout`. Returns the *new* callout (not the
      container), usable as a context manager, so more content can be
      added to it.

   .. py:method:: add(element) -> Container

      Append any pre-built :class:`Element`. A :class:`Section` or
      :class:`Callout` is re-levelled to fit here, together with its
      subsections and its default-levelled headings (explicit ``level=``
      values are kept), so a section built on its own gets the right level.

      :raises TypeError: for a :class:`Report` (use :meth:`extend`).

   .. py:method:: extend(source, label_prefix="") -> Container

      Append deep copies of *source*'s content — a :class:`Report`,
      :class:`Section` or :class:`Callout` (its children), or an iterable of
      elements — re-levelled to fit here. The source is not changed and can
      be merged again.

      Tables of contents are skipped when *source* is a container.
      *label_prefix* is prepended to every figure and table label in the
      copies and to the :func:`ref` cross-references that point to them,
      keeping labels unique when merging reports. Plot objects in figures
      are shared, not copied.

      :raises ValueError: for a *label_prefix* that would make an invalid
         label.

Elements
========

All elements subclass ``reportsmith.elements.Element`` and are
render-agnostic.

.. py:class:: Section(title, level=1, label="", landscape=False)

   Titled container; includes the full builder API from
   :class:`Container`. ``__enter__``/``__exit__`` are no-ops so it can be
   used with ``with`` for indentation. Renders as a heading at its depth
   followed by its children.

.. py:class:: Heading(content, level=1)

   :raises ValueError: unless ``1 <= level <= 6``.

.. py:class:: Paragraph(content)

.. py:class:: Quote(content)

   Renders as ``>``-prefixed lines (multiline-aware) in Markdown and
   ``<blockquote>`` in HTML.

.. py:class:: CodeBlock(source, language="")

   Markdown: fenced block whose fence widens if *source* contains a
   triple-backtick fence. HTML: ``<pre><code class="language-...">`` with
   escaped source.

.. py:class:: ListElement(items, ordered=False, start=1)

   Items are ``TextLike`` or nested :class:`ListElement` instances. A
   nested list attaches to the preceding item (indents in Markdown; goes
   inside the previous ``<li>`` in HTML) and does not consume a number in
   ordered lists, which count from *start*.

.. py:class:: DefinitionList(items)

   *items* is a sequence of ``(term, definition)`` pairs or a mapping from
   term to definition; both are ``TextLike``. Markdown: ``- **Term**:
   definition``. HTML: ``<dl>``. LaTeX: ``description``. PDF: bold term
   with the definition indented below.

   :raises ValueError: for an entry that isn't a pair.

.. py:class:: TaskList(items)

   *items* is a sequence of ``(done, text)`` pairs: a ``bool`` and
   ``TextLike``. Markdown: ``- [x]`` / ``- [ ]``. HTML: disabled
   checkboxes in ``<ul class="task-list">``. LaTeX: ``itemize`` with
   ``$\boxtimes$`` / ``$\square$`` (``amssymb``). PDF: drawn checkboxes.

   :raises ValueError: for an entry that isn't a ``(bool, text)`` pair.

.. py:class:: PageBreak()

   PDF: a new page, unless already at the top of one. LaTeX:
   ``\clearpage``. HTML: ``<div class="page-break">``, a break when
   printed. Markdown: an invisible ``<div style="break-after: page">``.

.. py:class:: Table(headers, rows, caption="", align=None, label="", widths=None, striped=False, footer=None, header_groups=None)

   :param headers: ``Sequence[TextLike]`` — one entry per column.
   :param rows: ``Sequence[Sequence[TextLike]]``.
   :param str caption: Numbered caption ("Table 1: ..."): an italic line
      after the table (Markdown), ``<caption>`` (HTML), ``\caption``
      (LaTeX). Tables without a caption aren't numbered.
   :param align: One of ``"left"``, ``"center"``, ``"right"`` per column;
      default all-left.
   :param str label: Name for :func:`ref`; requires a caption.
   :param widths: Relative column widths, one positive number per column;
      stored as fractions in ``widths``.
   :param bool striped: Shade every other body row.
   :param footer: A totals row (one cell per column), bold and set apart;
      cells may be :class:`Cell`.
   :param header_groups: A row above the headers that groups columns: text,
      or ``Cell(text, colspan=n)``, together filling every column.
   :raises TypeError: for a :class:`Cell` among the headers.
   :raises ValueError: for rows that don't fill the columns, merged cells
      that overlap or go past the last row, wrong ``align`` length, an
      invalid ``align`` value, or an invalid label / label without caption.

   Row and footer cells may be :class:`Cell` objects for styling; plain
   cells are unstyled. ``style_at(row, column)`` returns a body cell's
   :class:`CellStyle`, ``footer_styles`` maps footer columns to theirs.
   ``rows`` has an entry for every column, empty for those merged into
   another cell; ``row_cells(row)`` gives ``(column, content, rowspan,
   colspan)`` for the others.

   Markdown cells escape ``|`` and turn embedded newlines into ``<br>``.

   The constructors below share these keyword options:

   :param columns: Column keys to include, in order (second positional
      argument); default all.
   :param headers: Display labels — a sequence with one ``TextLike`` per
      selected column, or a mapping from column key to label.
   :param formats: A format string (``"{:,.2f}"``) or callable applied to
      every numeric cell, or a mapping from column key to format applied to
      every non-missing value in that column. Callables may return any
      ``TextLike``.
   :param align: As above; ``None`` right-aligns columns whose non-missing
      values are all numbers (``bool`` excluded) and left-aligns the rest.
   :param str missing: Cell text for ``None``, NaN, and pandas ``NA`` /
      ``NaT``; default ``""``.
   :param str caption: As above.
   :param str label: As above.
   :param widths, striped, footer: As above.
   :param styles: Mapping from column key to a function of the raw
      (unformatted) value returning ``Cell`` options (``{"color": "red",
      "bold": True}``) or ``None``. Not called for missing values.
   :raises ValueError: for column names in ``columns``, ``headers`` or
      ``formats`` that don't exist, or a ``headers`` sequence of the wrong
      length.

   .. py:classmethod:: from_records(records, columns=None, *, headers=None, formats=None, align=None, missing="", caption="", label="", widths=None, striped=False, footer=None, styles=None) -> Table

      Rows from an iterable of mappings. Columns default to the union of
      keys in first-seen order; keys absent from a record are missing.

      :raises TypeError: if a record is not a mapping.

   .. py:classmethod:: from_csv(source, columns=None, *, delimiter=",", encoding="utf-8", parse_numbers=True, headers=None, formats=None, align=None, missing="", caption="", label="", widths=None, striped=False, footer=None, styles=None) -> Table

      Rows from a CSV file path or open text file; the first row is the
      header. With ``parse_numbers``, a column whose values all parse as
      numbers becomes ``int``/``float`` (integers with leading zeros and
      thousands separators stay text). Empty fields are missing, short rows
      are padded, blank lines are skipped and a leading BOM is dropped.

      :raises ValueError: for empty input or a row with too many fields.

   .. py:classmethod:: from_dataframe(df, columns=None, *, index=False, headers=None, formats=None, align=None, missing="", caption="", label="", widths=None, striped=False, footer=None, styles=None) -> Table

      Rows from a pandas DataFrame (or any object with ``columns`` and
      ``itertuples()``); pandas is not imported. ``index=True`` prepends the
      index as a column headed by the index name.

      :raises TypeError: if *df* is not DataFrame-like.

.. py:class:: Equation(tex, label="")

   A display equation written in TeX. Labelled equations are numbered in
   document order; unlabelled ones are not. LaTeX: ``\[...\]``, or an
   ``equation`` environment with ``\label``. Markdown: ``$$...$$`` (with
   ``\tag{n}``). HTML: ``<div class="equation">\[...\]</div>`` typeset
   by MathJax. PDF: typeset with matplotlib's mathtext when installed and
   able to parse it — multi-line environments (``aligned``, ``cases``,
   matrices, ``array``, ``gathered``) cell by cell — else approximated in
   Unicode text. Word: an editable Word equation.

   :raises ValueError: for empty *tex* or an invalid *label*.

.. py:class:: Figure(source, caption="", alt="", label="", width=None, dpi=200)

   An image with an optional numbered caption ("Figure 1: ...").

   :param source: An image file path (``str`` or :class:`pathlib.Path`;
      not a URL), image bytes (PNG, JPEG, GIF or SVG, detected from the
      content), or a plot object with a matplotlib-style ``savefig()``
      method. matplotlib is never imported.
   :param str caption: Numbered caption; figures without one aren't
      numbered.
   :param str alt: Alternative text; defaults to the caption.
   :param str label: Name for :func:`ref`; requires a caption.
   :param width: Fraction (0, 1] of the text width; ``None`` fills the
      width in PDF and scales down to fit elsewhere.
   :param int dpi: Resolution for rendering plots to PNG.
   :raises TypeError: for any other source type.
   :raises ValueError: for unrecognized bytes, a URL, an invalid width, or
      an invalid label / label without caption.

   Paths are referenced as-is in Markdown, HTML and LaTeX and embedded in
   PDF. Plots and bytes are embedded as data URIs in HTML (and in Markdown
   without an assets folder), written to files for Markdown/LaTeX by
   ``save_markdown()`` / ``save_latex()`` (plots as vector PDF for LaTeX;
   SVG can't be used in LaTeX), and embedded in PDF.

   .. py:method:: image_data(plot_format="png") -> tuple[bytes, str]

      The image as ``(bytes, format)``; plots are rendered as
      *plot_format*.

.. py:class:: Cell(content, color=None, background=None, bold=False, colspan=1, rowspan=1)

   A styled table cell, usable in a table's rows and footer (not headers).

   :param content: ``TextLike``.
   :param color: Text colour: ``"red"``, ``"green"``, ``"amber"``,
      ``"blue"``, ``"gray"`` (or ``"grey"``), or a hex value such as
      ``"#7c3aed"`` or ``"#eef"``.
   :param background: Background colour, same choices; names use pale
      tints.
   :param bool bold: Bold text (the only style Markdown can show).
   :param int colspan: How many columns the cell covers.
   :param int rowspan: How many rows it covers (body cells only).
   :raises ValueError: for an unknown colour, or a span below 1.

   Named colours follow the HTML theme (light shades when printing); hex
   values are used as given. HTML: classes ``cell-<name>`` /
   ``cell-bg-<name>`` / ``cell-bold`` or inline styles. LaTeX:
   ``\textcolor`` / ``\cellcolor`` (``colortbl``) / ``\textbf``. PDF:
   per-cell colour, fill and bold.

.. py:class:: CellStyle(color=None, background=None, bold=False)

   Frozen dataclass holding a cell's normalized style; false when empty.

.. py:class:: Image(src, alt="", title="")

   A plain, unnumbered image; *src* may be a remote URL. In LaTeX the
   title (or alt text) becomes an unnumbered ``\caption*``.

.. py:class:: HorizontalRule()

.. py:class:: Raw(content, format="both")

   Verbatim passthrough. ``format`` is ``"markdown"``, ``"html"``,
   ``"latex"``, or ``"both"`` (Markdown and HTML); the content is emitted
   only when the output format matches, otherwise skipped.

   :raises ValueError: for any other ``format`` value.

   .. warning:: Content is **not escaped** — pass trusted content only.

.. py:class:: TableOfContents(title=None, depth=3)

   Lists every :class:`Section` and :class:`Heading` in the report, in
   document order, wherever the element is placed. ``depth`` limits the
   levels listed (1 = top-level sections only). ``title=None`` uses the
   report's "contents" label ("Contents", "Spis treści", ...); an empty
   ``title`` omits the title line.

   Markdown: bold title plus a nested list of links to GitHub-style heading
   anchors. HTML: ``<nav class="toc">`` with nested links; headings gain
   matching ``id`` attributes. LaTeX: ``\tableofcontents`` with
   ``tocdepth`` set to ``depth`` (needs two compilation passes). PDF:
   linked entries with page numbers; only the first TOC in a report is
   rendered, and content after it starts on a new page.

   :raises ValueError: unless ``1 <= depth <= 5``.

.. py:class:: CaptionList(kind="figure", title=None)

   Lists the report's captioned figures (``kind="figure"``) or tables
   (``"table"``), with page numbers in PDF, LaTeX and Word. ``title=None``
   uses the report's "list_of_figures" / "list_of_tables" label; ``""``
   omits the title. Nothing is rendered when there is nothing to list.

   :raises ValueError: for any other ``kind``.

.. py:class:: Callout(kind="note", content=None, title="", level=1)

   A highlighted box holding block content. Includes the builder API from
   :class:`Container` and supports ``with``.

   :param str kind: ``"note"``, ``"tip"``, ``"important"``, ``"warning"``
      or ``"caution"``.
   :param content: Optional ``TextLike``; becomes the first paragraph.
   :param str title: Shown above the content; defaults to the kind's label
      in the report's language ("Warning", "Ostrzeżenie", ...).
   :raises ValueError: for any other ``kind``.
   :raises TypeError: from ``section()``, ``toc()``, or ``add()`` with a
      :class:`Section` or :class:`TableOfContents` — callouts never affect
      the document outline. Use ``heading()`` for a heading inside one.

   Markdown: a GitHub alert (``> [!NOTE]``); a custom title becomes a bold
   first line. HTML: ``<div class="callout callout-KIND">`` with a
   ``callout-title`` paragraph, styled per kind by the default stylesheet.
   LaTeX: a breakable ``tcolorbox`` (``rscallout`` environment defined in
   the built-in preamble). PDF: a coloured bar and title that continue
   across page breaks.

.. _highlighting:

Syntax highlighting
===================

Optional, via Pygments (``pip install reportsmith[highlight]``), and off
unless ``highlight=True`` is passed to an HTML, LaTeX or PDF export. Code
blocks whose ``language`` Pygments recognises are coloured; others stay
plain. Markdown output is unchanged.

Inline spans
============

.. py:class:: Inline(style, text, href="", children=())

   Frozen dataclass representing a styled span of text. An ``Inline`` with
   an unknown style renders as its plain text in every format. ``children``
   holds the content of a span that contains other spans; ``text`` is always
   its plain text.

   The *text* of :func:`bold`, :func:`italic`, :func:`strike`, :func:`sub`,
   :func:`sup` and :func:`link` is ``TextLike``: a string, another span, or a
   list mixing the two.

.. py:function:: bold(text) -> Inline

   Markdown ``**text**``; HTML ``<strong>``.

.. py:function:: italic(text) -> Inline

   Markdown ``*text*``; HTML ``<em>``.

.. py:function:: code(text) -> Inline

   Markdown ````text````; HTML ``<code>``.

.. py:function:: link(text, href) -> Inline

   Markdown ``[text](href)``; HTML ``<a href="...">``.

   :raises ValueError: if *text* contains a link, :func:`ref` or
      :func:`footnote`.

.. py:function:: strike(text) -> Inline

   Markdown ``~~text~~``; HTML ``<del>``; LaTeX ``\sout`` (``ulem``).

.. py:function:: sub(text) -> Inline
.. py:function:: sup(text) -> Inline

   Subscript / superscript. Markdown and HTML ``<sub>`` / ``<sup>``;
   LaTeX ``\textsubscript`` / ``\textsuperscript``.

.. py:function:: math(tex) -> Inline

   Inline math written in TeX, e.g. ``math(r"E = mc^2")``. LaTeX
   ``\(...\)``; Markdown ``$...$``; HTML ``\(...\)`` typeset by
   MathJax; Word an editable equation; PDF and plain-text uses
   (bookmarks, TOC entries) a Unicode approximation ("E = mc²"). Raises ``ValueError`` for empty *tex*.

.. py:function:: ref(label, text="") -> Inline

   A cross-reference to the section, equation, or captioned figure or
   table, with this *label*: "Section 2.1" / "Equation 1" / "Figure 2" /
   "Table 1", or *text* if given.
   An unnumbered section is referred to by its title. A link in HTML, LaTeX
   (``\hyperref`` + ``\ref*``) and PDF; plain text in Markdown and in PDF
   table cells. Raises ``ValueError`` at render time for an unknown label.

.. py:function:: footnote(text) -> Inline

   A footnote whose note is *text*, numbered in document order and shown
   as a marker where it is placed. Markdown: ``[^n]`` with definitions at
   the end. HTML: linked superscript markers and a ``<section
   class="footnotes">`` list. LaTeX: ``\footnote`` (headings get a short
   title without it for the TOC and bookmarks). PDF: linked superscript
   markers and a "Notes" section at the end. Footnotes are left out of TOC
   entries and heading anchors.

Renderers
=========

Each renderer exposes ``render(report)``. :meth:`Report.to_markdown`,
:meth:`Report.to_html`, :meth:`Report.to_latex`, and :meth:`Report.to_pdf`
are convenience wrappers around these.

.. py:class:: MarkdownRenderer(assets_dir=None, assets_url=None, front_matter=False)

   GitHub-flavored Markdown. Blocks are separated by blank lines; table
   alignment uses ``:---`` / ``:---:`` / ``---:`` markers. Figures made
   from plots or image bytes are written into *assets_dir* when given and
   referenced as *assets_url* + file name (default: the directory path);
   otherwise they are embedded as data URIs. ``front_matter=True``
   prepends a YAML block with the report's metadata.

   .. py:method:: render(report) -> str

.. py:class:: HtmlRenderer(full_document=True, css=None, theme="auto", highlight=False)

   :param bool full_document: ``True`` produces a complete
      ``<!DOCTYPE html>`` page with ``<title>`` from the report title and
      the stylesheet embedded in ``<style>``; ``False`` produces body
      markup only.
   :param css: ``None`` uses ``reportsmith.renderers.html.DEFAULT_CSS`` — a
      variable-based stylesheet with automatic dark mode
      (``prefers-color-scheme``). Pass any CSS string to replace it, or
      concatenate with ``DEFAULT_CSS`` to extend it.
   :param str theme: ``"auto"``, ``"light"`` or ``"dark"`` — which colours
      the default stylesheet uses (ignored when *css* is given). Every
      theme prints with light colours.
   :param bool highlight: Colour code blocks with Pygments; token colours
      are appended to the stylesheet (also to a custom *css*).
   :raises ValueError: for an unknown *theme*.
   :raises ImportError: for ``highlight=True`` without Pygments.

.. py:function:: reportsmith.renderers.html.page_css(report) -> str

   ``@page`` rules for the report's page setup and running header and footer
   (margin boxes), included in full HTML documents; ``""`` when there are
   none.

.. py:function:: reportsmith.renderers.html.theme_css(theme="auto", brand=None) -> str

   The default stylesheet for a theme; ``DEFAULT_CSS`` is
   ``theme_css("auto")``. All colours are CSS variables: ``--text``,
   ``--muted``, ``--border``, ``--accent``, ``--code-bg``, ``--bg``,
   ``--note``, ``--tip``, ``--important``, ``--warning``, ``--caution``.
   Includes a print stylesheet. *brand* adds a report's :class:`Theme`.

   All text content and attribute values are HTML-escaped; table alignment
   is emitted as inline ``text-align`` styles.

   .. py:method:: render(report) -> str

.. py:class:: LatexRenderer(full_document=True, document_class="article", class_options="11pt,a4paper", preamble="", numbered=False, assets_dir=None, assets_url=None, highlight=False)

   :param bool full_document: ``True`` produces a complete document
      (preamble, ``\maketitle`` block, body) that compiles with pdfLaTeX,
      XeLaTeX, or LuaLaTeX; ``False`` produces the body only, for
      ``\input`` into an existing document.
   :param str document_class: The ``\documentclass``.
   :param str class_options: Class options; ``""`` for none.
   :param str preamble: Extra preamble appended after
      ``reportsmith.renderers.latex.DEFAULT_PREAMBLE``.
   :param bool numbered: Number sections (three levels). Unnumbered
      sections are still bookmarked. ``Report(section_numbers=...)`` takes
      precedence. The page header and footer use ``fancyhdr`` and
      ``lastpage``; headings inside callouts are unnumbered (starred).
   :param assets_dir: Where figures made from plots or image bytes are
      written (required if the report has any); referenced as
      *assets_url* + file name, default the directory path.
   :param bool highlight: Colour code blocks with Pygments; its ``\PY``
      macros are added to the preamble of a full document.

   All text is LaTeX-escaped (also available as
   ``reportsmith.renderers.latex.escape_latex``). Tables use ``longtable``
   and ``booktabs``; code blocks use ``fancyvrb``; remote (``http(s)://``)
   images render as links; empty lists and zero-column tables are omitted;
   only :class:`Raw` content with ``format="latex"`` is emitted.

   .. py:method:: render(report) -> str

.. py:class:: DocxRenderer(highlight=False)

   Renders a Report to a Word document: an Office Open XML package written
   with the standard library. Headings use Word's built-in heading styles;
   footnotes are Word footnotes; lists use Word numbering; tables repeat
   their header row; figures are embedded pictures, SVG figures and plots
   as SVG with a PNG fallback (missing files become placeholders);
   ``ref()`` and TOC entries are
   internal links; the TOC is a Word TOC field that Word updates (adding
   page numbers) when the file is opened; headers and footers use PAGE /
   NUMPAGES fields. Math becomes editable Word equations (Office Math,
   via ``reportsmith.omml.tex_to_omml``). :class:`Raw` content is
   skipped. Output is deterministic: the same report gives the same bytes.

   .. py:method:: render(report) -> bytes

.. py:class:: PdfRenderer(fonts=None, mono_fonts=None, highlight=False)

   Renders a Report to a PDF document (A4, unless the report has a
   :class:`Page`). Requires the optional ``fpdf2``
   dependency (``pip install reportsmith[pdf]``), imported lazily on
   :meth:`render <PdfRenderer.render>`.

   :param fonts: optional ``(regular, bold, italic, bold-italic)`` TTF path
      quadruple for body text. ``None`` uses the font of the report's
      :class:`Theme`, or auto-detects a Unicode-capable
      system family (Arial/Segoe UI on Windows, DejaVu on Linux, Arial on
      macOS); ``()`` forces the built-in Latin-1 core Helvetica, degrading
      unsupported characters to ``?``.
   :param mono_fonts: same, for code; auto-detects Consolas/DejaVu Mono and
      falls back to core Courier.
   :param bool highlight: Colour code blocks with Pygments.

   The document properties hold the report's title, author, description
   (subject), keywords and language, with ``reportsmith <version>`` as the
   creator.

   Sections become PDF outline bookmarks; links are clickable; missing
   images render as a ``[Image: alt]`` placeholder; table cells keep
   bold, italic, strikethrough and links (code and cross-references become
   plain text); :class:`Raw` content is skipped.

   .. py:method:: render(report) -> bytes

Command line
============

``reportsmith build INPUT -o FILE [-o FILE ...] [options]`` builds a report
from a Markdown file; ``reportsmith build --help`` lists the options, and
:doc:`user-guide` explains them. ``python -m reportsmith`` is the same command.

.. py:function:: reportsmith.cli.main(argv=None) -> int

   Run the command with a list of arguments (default ``sys.argv[1:]``).
   Returns 0, or 1 after printing an error; wrong usage raises
   :class:`SystemExit` with status 2.

Exceptions
==========

===================================================  ==============================
Condition                                            Raised
===================================================  ==============================
Heading level outside 1–6                            ``ValueError`` (construction)
Table row width mismatch                             ``ValueError`` (construction)
Invalid or mis-sized ``align``                       ``ValueError`` (construction)
Invalid ``Raw`` format                               ``ValueError`` (construction)
Malformed definition-list or task-list entry         ``ValueError`` (construction)
``save()`` with an unknown file extension            ``ValueError``
``keywords`` given as a single string                ``TypeError`` (construction)
Bad ``widths``/``footer`` length, unknown colour     ``ValueError`` (construction)
``Cell`` in table headers                            ``TypeError`` (construction)
``styles`` function returning a non-dict             ``TypeError`` (construction)
Bad header/footer template or numbering depth        ``ValueError`` (construction)
Invalid section label                                ``ValueError`` (construction)
Unknown HTML ``theme``                               ``ValueError`` (render)
``highlight=True`` without Pygments                  ``ImportError`` (render)
``add()`` given a ``Report``; sections in a callout  ``TypeError``
``TableOfContents`` depth outside 1–5                ``ValueError`` (construction)
Invalid figure source, width or label                ``ValueError`` / ``TypeError``
Label without a caption                              ``ValueError`` (construction)
Duplicate label, or ``ref()`` to an unknown label    ``ValueError`` (render)
Figure from plot/bytes in LaTeX without assets dir   ``ValueError`` (render)
Renderer meets an unknown ``Element`` subclass       ``TypeError`` (render)
PDF export without ``fpdf2`` installed               ``ImportError`` (render)
===================================================  ==============================
