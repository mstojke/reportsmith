"""Block-level report elements.

Every element knows nothing about output formats; rendering lives in
``reportsmith.renderers``. ``Section`` is a container element that also mixes in
the builder API, so content can be added to a report or any nested section
with the same methods.
"""

from __future__ import annotations

import copy
import io
import re
from collections.abc import Mapping
from pathlib import Path
from dataclasses import dataclass
from typing import IO, TYPE_CHECKING, Any, Callable, Iterable, Optional, Sequence, Union

from .colors import check_color
from .inline import Inline, InlineContent, TextLike, map_spans, normalize

if TYPE_CHECKING:
    from .data import Formats, Headers


class Element:
    """Base class for all block elements."""


class Heading(Element):
    def __init__(self, content: TextLike, level: int = 1):
        if not 1 <= level <= 6:
            raise ValueError(f"Heading level must be 1-6, got {level}")
        self.parts: list[InlineContent] = normalize(content)
        self.level = level
        # True when the level came from the container (heading() without a
        # level); such headings follow their container when it is re-levelled.
        self._auto_level = False


class Paragraph(Element):
    def __init__(self, content: TextLike):
        self.parts: list[InlineContent] = normalize(content)


class Quote(Element):
    def __init__(self, content: TextLike):
        self.parts: list[InlineContent] = normalize(content)


class CodeBlock(Element):
    def __init__(self, source: str, language: str = ""):
        self.source = source
        self.language = language


class Equation(Element):
    """A display equation written in TeX (without ``$`` delimiters).

    A labelled equation is numbered "(1)", "(2)", ... in document order, and
    :func:`~reportsmith.ref` refers to it as "Equation 1"; unlabelled
    equations are not numbered.
    """

    def __init__(self, tex: str, label: str = ""):
        if not tex.strip():
            raise ValueError("An equation needs some TeX")
        self.tex = tex.strip()
        self.label = _check_label_format(label) if label else ""


class ListElement(Element):
    """Bullet or numbered list. Items may be plain/inline text or nested lists.
    ``start`` is the first number of a numbered list."""

    def __init__(self, items: Sequence, ordered: bool = False, start: int = 1):
        if start < 0:
            raise ValueError(f"A list can't start at {start}")
        self.ordered = ordered
        self.start = start
        self.items: list = []
        for item in items:
            if isinstance(item, ListElement):
                self.items.append(item)
            else:
                self.items.append(normalize(item))


class DefinitionList(Element):
    """Terms with their definitions: a sequence of ``(term, definition)``
    pairs, or a mapping from term to definition. Both are inline text."""

    def __init__(self, items: Union[Mapping[Any, Any], Sequence[Sequence[Any]]]):
        pairs = list(items.items()) if isinstance(items, Mapping) else list(items)
        self.items: list[tuple[list[InlineContent], list[InlineContent]]] = []
        for i, pair in enumerate(pairs):
            if isinstance(pair, (str, bytes)) or len(pair) != 2:
                raise ValueError(f"Definition {i} must be a (term, definition) pair")
            term, definition = pair
            self.items.append((normalize(term), normalize(definition)))


class TaskList(Element):
    """A checklist: a sequence of ``(done, text)`` pairs, where ``done`` is a
    bool and ``text`` is inline text."""

    def __init__(self, items: Sequence[Sequence[Any]]):
        self.items: list[tuple[bool, list[InlineContent]]] = []
        for i, pair in enumerate(items):
            if isinstance(pair, (str, bytes)) or len(pair) != 2 or not isinstance(pair[0], bool):
                raise ValueError(f"Task {i} must be a (done, text) pair with a bool first")
            self.items.append((pair[0], normalize(pair[1])))


class PageBreak(Element):
    """Start a new page: in PDF and LaTeX, and when printing HTML."""


@dataclass(frozen=True)
class CellStyle:
    """How a table cell is styled. Colours are names from
    ``reportsmith.colors.NAMES`` or ``"#rrggbb"``."""

    color: Optional[str] = None
    background: Optional[str] = None
    bold: bool = False

    def __bool__(self) -> bool:
        return bool(self.color or self.background or self.bold)


class Cell:
    """Table cell content with styling, usable wherever a table takes a cell.

    ``color`` (text) and ``background`` are colour names — ``"red"``,
    ``"green"``, ``"amber"``, ``"blue"``, ``"gray"`` — or hex values like
    ``"#b91c1c"``; names adapt to the HTML dark theme. Markdown shows only
    ``bold``.

    ``colspan`` and ``rowspan`` merge the cell with those to its right and
    below it. Leave the merged-away cells out of their rows, as in HTML.
    Markdown can't merge cells, so there they are left empty.
    """

    def __init__(
        self,
        content: TextLike,
        color: Optional[str] = None,
        background: Optional[str] = None,
        bold: bool = False,
        colspan: int = 1,
        rowspan: int = 1,
    ):
        for name, value in (("colspan", colspan), ("rowspan", rowspan)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a whole number from 1, got {value!r}")
        self.colspan = colspan
        self.rowspan = rowspan
        self.parts: list[InlineContent] = normalize(content)
        self.style = CellStyle(
            check_color(color, "color"), check_color(background, "background"), bool(bold)
        )

    def __repr__(self) -> str:
        return f"Cell({self.parts!r}, {self.style!r})"


def _cell(value: Any, where: str) -> tuple[list[InlineContent], CellStyle]:
    if isinstance(value, Cell):
        return value.parts, value.style
    return normalize(value), CellStyle()


def _span(value: Any) -> tuple[int, int]:
    """A cell's (rowspan, colspan)."""
    return (value.rowspan, value.colspan) if isinstance(value, Cell) else (1, 1)


def _spread(cells: Iterable[Any], width: int, what: str) -> list[tuple[int, Any, int]]:
    """``(column, cell, colspan)`` for a single row of cells, which must fill
    the table's columns (or be empty)."""
    cells = list(cells)
    if any(_span(value)[0] > 1 for value in cells):
        raise ValueError(f"Cells in {what} can't have a rowspan")
    out, j = [], 0
    for value in cells:
        out.append((j, value, _span(value)[1]))
        j += _span(value)[1]
    if j != width and (cells or what == "footer"):
        raise ValueError(f"{what} has {j} cells, expected {width}")
    return out


class Table(Element):
    """A table. Cells are inline text or :class:`Cell` objects (for styling).

    ``widths`` gives relative column widths (``[3, 1, 1]``), ``striped``
    shades every other body row, and ``footer`` adds a totals row below the
    body, set apart and in bold.

    ``header_groups`` adds a row above the headers that groups columns: its
    cells are text, or ``Cell(text, colspan=2)`` to cover several columns.
    Cells with ``colspan`` / ``rowspan`` can also be used in rows (and
    ``colspan`` in the footer).
    """

    def __init__(
        self,
        headers: Sequence[TextLike],
        rows: Sequence[Sequence[Union[TextLike, "Cell"]]],
        caption: str = "",
        align: Optional[Sequence[str]] = None,
        label: str = "",
        widths: Optional[Sequence[float]] = None,
        striped: bool = False,
        footer: Optional[Sequence[Union[TextLike, "Cell"]]] = None,
        header_groups: Optional[Sequence[Union[TextLike, "Cell"]]] = None,
    ):
        if any(isinstance(h, Cell) for h in headers):
            raise TypeError("Header cells can't be styled or merged; use header_groups to group columns")
        self.headers = [normalize(h) for h in headers]
        width = len(self.headers)
        self.rows: list[list[list[InlineContent]]] = []
        # (row, column) -> style, for styled body cells only
        self.cell_styles: dict[tuple[int, int], CellStyle] = {}
        # Merged cells: (row, column) of the top-left cell -> (rowspan, colspan),
        # and of every other cell in it -> the top-left one. ``rows`` keeps one
        # entry per column, empty for merged-away cells.
        self.spans: dict[tuple[int, int], tuple[int, int]] = {}
        self.merged: dict[tuple[int, int], tuple[int, int]] = {}
        all_rows = [list(row) for row in rows]
        for i, cells in enumerate(all_rows):
            parsed: list[list[InlineContent]] = [[] for _ in range(width)]
            taken = sum((i, j) in self.merged for j in range(width))
            filled = taken + sum(_span(value)[1] for value in cells)
            if filled != width:
                if filled == len(cells):  # nothing merged
                    raise ValueError(f"Row {i} has {len(cells)} cells, expected {width}")
                raise ValueError(f"Row {i} fills {filled} columns with its merged cells, expected {width}")
            if width and not cells:
                raise ValueError(f"Row {i} has no cells of its own; use smaller rowspans")
            j = 0
            for value in cells:
                while (i, j) in self.merged:
                    j += 1
                parsed[j], style = _cell(value, "row")
                if style:
                    self.cell_styles[(i, j)] = style
                rowspan, colspan = _span(value)
                if (rowspan, colspan) != (1, 1):
                    if i + rowspan > len(all_rows):
                        raise ValueError(f"The rowspan of a cell in row {i} goes past the last row")
                    self.spans[(i, j)] = (rowspan, colspan)
                    for k in range(i, i + rowspan):
                        for m in range(j, j + colspan):
                            if (k, m) in self.merged:
                                raise ValueError(f"Merged cells overlap in row {k}")
                            if (k, m) != (i, j):
                                self.merged[(k, m)] = (i, j)
                j += colspan
            self.rows.append(parsed)
        self.footer: Optional[list[list[InlineContent]]] = None
        self.footer_styles: dict[int, CellStyle] = {}
        self.footer_spans: dict[int, int] = {}  # column -> colspan, for merged cells
        if footer is not None:
            self.footer = [[] for _ in range(width)]
            for j, value, colspan in _spread(footer, width, "footer"):
                self.footer[j], style = _cell(value, "footer")
                if style:
                    self.footer_styles[j] = style
                if colspan > 1:
                    self.footer_spans[j] = colspan
        #: ``(first column, content, columns)`` for each cell above the headers.
        self.header_groups: list[tuple[int, list[InlineContent], int]] = []
        for j, value, colspan in _spread(header_groups or (), width, "header_groups"):
            parts, style = _cell(value, "header_groups")
            if style:
                raise TypeError("Header cells can't be styled; header_groups cells only take colspan")
            self.header_groups.append((j, parts, colspan))
        self.widths: Optional[list[float]] = None
        if widths is not None:
            values = list(widths)
            if len(values) != width:
                raise ValueError("widths must have one entry per column")
            if not all(isinstance(w, (int, float)) and not isinstance(w, bool) and w > 0 for w in values):
                raise ValueError("widths must be positive numbers")
            total = float(sum(values))
            self.widths = [w / total for w in values]  # fractions of the table width
        self.striped = bool(striped)
        self.caption = caption
        self.label = _check_label(label, caption)
        if align is not None:
            if len(align) != width:
                raise ValueError("align must have one entry per column")
            for a in align:
                if a not in ("left", "center", "right"):
                    raise ValueError(f"Invalid alignment: {a!r}")
        self.align = list(align) if align is not None else ["left"] * width

    def style_at(self, row: int, column: int) -> CellStyle:
        """The style of a body cell (empty when it isn't styled)."""
        return self.cell_styles.get((row, column), CellStyle())

    def row_cells(self, row: int) -> list[tuple[int, list[InlineContent], int, int]]:
        """``(column, content, rowspan, colspan)`` for each cell of a body row,
        leaving out those merged into another."""
        return [
            (j, parts, *self.spans.get((row, j), (1, 1)))
            for j, parts in enumerate(self.rows[row]) if (row, j) not in self.merged
        ]

    def footer_cells(self) -> list[tuple[int, list[InlineContent], int]]:
        """``(column, content, colspan)`` for each cell of the footer."""
        out, j = [], 0
        while self.footer is not None and j < len(self.footer):
            colspan = self.footer_spans.get(j, 1)
            out.append((j, self.footer[j], colspan))
            j += colspan
        return out

    # -- construction from data ------------------------------------------
    # Shared options: ``columns`` selects and orders columns; ``headers``
    # relabels them (a list, or a column -> label mapping); ``formats`` is a
    # format string / callable applied to every numeric cell, or a
    # column -> format mapping applied to every value in that column;
    # ``missing`` replaces None/NaN/NA; ``align=None`` right-aligns numeric
    # columns and left-aligns the rest.

    @classmethod
    def from_records(
        cls,
        records: Iterable[Mapping[Any, Any]],
        columns: Optional[Sequence[Any]] = None,
        *,
        headers: Headers = None,
        formats: Formats = None,
        align: Optional[Sequence[str]] = None,
        missing: str = "",
        caption: str = "",
        label: str = "",
        widths: Optional[Sequence[float]] = None,
        striped: bool = False,
        footer: Optional[Sequence[Any]] = None,
        styles: Optional[Mapping[Any, Callable[[Any], Any]]] = None,
        header_groups: Optional[Sequence[Any]] = None,
    ) -> "Table":
        """Build a table from a sequence of dicts (keys become headers)."""
        from .data import from_records

        return from_records(
            records, columns, headers=headers, formats=formats,
            align=align, missing=missing, caption=caption, label=label,
            widths=widths, striped=striped, footer=footer, styles=styles,
            header_groups=header_groups,
        )

    @classmethod
    def from_csv(
        cls,
        source: Union[str, Path, IO[str]],
        columns: Optional[Sequence[str]] = None,
        *,
        delimiter: str = ",",
        encoding: str = "utf-8",
        parse_numbers: bool = True,
        headers: Headers = None,
        formats: Formats = None,
        align: Optional[Sequence[str]] = None,
        missing: str = "",
        caption: str = "",
        label: str = "",
        widths: Optional[Sequence[float]] = None,
        striped: bool = False,
        footer: Optional[Sequence[Any]] = None,
        styles: Optional[Mapping[Any, Callable[[Any], Any]]] = None,
        header_groups: Optional[Sequence[Any]] = None,
    ) -> "Table":
        """Build a table from a CSV file path or open text file.

        The first row is the header. With ``parse_numbers=True`` numeric
        fields become numbers (so formats and auto-alignment apply);
        integers with leading zeros stay text.
        """
        from .data import from_csv

        return from_csv(
            source, columns, delimiter=delimiter, encoding=encoding,
            parse_numbers=parse_numbers, headers=headers, formats=formats,
            align=align, missing=missing, caption=caption, label=label,
            widths=widths, striped=striped, footer=footer, styles=styles,
            header_groups=header_groups,
        )

    @classmethod
    def from_dataframe(
        cls,
        df: Any,
        columns: Optional[Sequence[Any]] = None,
        *,
        index: bool = False,
        headers: Headers = None,
        formats: Formats = None,
        align: Optional[Sequence[str]] = None,
        missing: str = "",
        caption: str = "",
        label: str = "",
        widths: Optional[Sequence[float]] = None,
        striped: bool = False,
        footer: Optional[Sequence[Any]] = None,
        styles: Optional[Mapping[Any, Callable[[Any], Any]]] = None,
        header_groups: Optional[Sequence[Any]] = None,
    ) -> "Table":
        """Build a table from a pandas DataFrame (pandas is not required by
        reportsmith itself). ``index=True`` adds the index as the first column."""
        from .data import from_dataframe

        return from_dataframe(
            df, columns, index=index, headers=headers, formats=formats,
            align=align, missing=missing, caption=caption, label=label,
            widths=widths, striped=striped, footer=footer, styles=styles,
            header_groups=header_groups,
        )


class Image(Element):
    def __init__(self, src: str, alt: str = "", title: str = ""):
        self.src = src
        self.alt = alt
        self.title = title


_LABEL_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*")


def _check_label_format(label: str) -> str:
    if not _LABEL_RE.fullmatch(label):
        raise ValueError(
            f"Invalid label {label!r}: use letters, digits, '_', '.', ':' or '-', "
            "starting with a letter or digit"
        )
    return label


def _check_label(label: str, caption: str) -> str:
    if not label:
        return ""
    _check_label_format(label)
    if not caption:
        raise ValueError(f"Label {label!r} needs a caption: only captioned items are numbered")
    return label


def _sniff_image(data: bytes) -> str:
    head = data[:512].lstrip()
    if head.startswith(b"\x89PNG"):
        return "png"
    if head.startswith(b"\xff\xd8"):
        return "jpeg"
    if head.startswith(b"GIF8"):
        return "gif"
    if head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in data[:2048]):
        return "svg"
    raise ValueError("Unrecognized image data: expected PNG, JPEG, GIF or SVG bytes")


class Figure(Element):
    """An image with an optional numbered caption.

    ``source`` is an image file path, image bytes (PNG, JPEG, GIF or SVG),
    or a plot object with a matplotlib-style ``savefig()`` method (matplotlib
    itself is never imported). Captioned figures are numbered "Figure 1",
    "Figure 2", ... in document order; ``label`` lets :func:`~reportsmith.ref`
    refer to one. ``width`` is a fraction (0-1] of the text width.
    """

    def __init__(
        self,
        source: Union[str, Path, bytes, Any],
        caption: str = "",
        alt: str = "",
        label: str = "",
        width: Optional[float] = None,
        dpi: int = 200,
    ):
        if isinstance(source, (str, Path)):
            path = str(source)
            if path.startswith(("http://", "https://")):
                raise ValueError("Figures need a local file; use image() for remote images")
            self.kind = "path"
            self.format = Path(path).suffix.lower().lstrip(".").replace("jpg", "jpeg")
        elif isinstance(source, (bytes, bytearray)):
            self.kind = "bytes"
            self.format = _sniff_image(bytes(source))
            source = bytes(source)
        elif callable(getattr(source, "savefig", None)):
            self.kind = "plot"
            self.format = ""  # chosen per output format
        else:
            raise TypeError(
                "Figure source must be a path, image bytes, or an object with savefig(), "
                f"got {type(source).__name__}"
            )
        if width is not None and not 0 < width <= 1:
            raise ValueError(f"width must be a fraction in (0, 1], got {width}")
        # A path, bytes or plot object, as told by ``kind``.
        self.source: Any = source
        self.caption = caption
        self.alt = alt or caption
        self.label = _check_label(label, caption)
        self.width = width
        self.dpi = dpi

    def __deepcopy__(self, memo: dict) -> "Figure":
        # The source (a plot object or bytes) is shared, not copied:
        # deep-copying a matplotlib figure is slow and unnecessary.
        return copy.copy(self)

    def image_data(self, plot_format: str = "png") -> tuple[bytes, str]:
        """The image as ``(bytes, format)``; plots are rendered as ``plot_format``."""
        if self.kind == "path":
            return Path(self.source).read_bytes(), self.format
        if self.kind == "bytes":
            return self.source, self.format
        buffer = io.BytesIO()
        self.source.savefig(buffer, format=plot_format, dpi=self.dpi, bbox_inches="tight")
        return buffer.getvalue(), plot_format


class HorizontalRule(Element):
    pass


class Raw(Element):
    """Format-specific passthrough content.

    Rendered verbatim when the output format matches (``"markdown"``,
    ``"html"`` or ``"latex"``); skipped otherwise. ``format="both"`` emits
    in both Markdown and HTML.
    """

    def __init__(self, content: str, format: str = "both"):
        if format not in ("markdown", "html", "latex", "both"):
            raise ValueError(
                f"format must be 'markdown', 'html', 'latex' or 'both', got {format!r}"
            )
        self.content = content
        self.format = format


class TableOfContents(Element):
    """A table of contents listing the report's sections and headings.

    Always covers the whole report, wherever it is placed. ``depth`` limits
    how many heading levels are listed: 1 lists only top-level sections, 2
    adds their subsections, and so on (up to 5). ``title=None`` (default)
    uses the report's "Contents" label, in its language; ``""`` means no
    title.
    """

    def __init__(self, title: Optional[str] = None, depth: int = 3):
        if not 1 <= depth <= 5:
            raise ValueError(f"TOC depth must be 1-5, got {depth}")
        self.title = title
        self.depth = depth


class CaptionList(Element):
    """A list of the report's figures or tables: every one with a caption,
    with its page number in PDF, LaTeX and Word.

    ``kind`` is ``"figure"`` or ``"table"``. ``title`` defaults to "List of
    figures" / "List of tables" in the report's language; ``""`` leaves it
    out. A list with nothing to show is left out altogether.
    """

    def __init__(self, kind: str = "figure", title: Optional[str] = None):
        if kind not in ("figure", "table"):
            raise ValueError(f"kind must be 'figure' or 'table', got {kind!r}")
        self.kind = kind
        self.title = title


class Container(Element):
    """Mixin providing the fluent builder API shared by Report and Section."""

    def __init__(self) -> None:
        self.children: list[Element] = []
        self._level = 0  # heading depth of this container

    def add(self, element: Element) -> "Container":
        """Append a pre-built element. Returns self for chaining.

        A section or callout (and everything in it) is re-levelled to fit
        here, so a standalone ``Section`` gets the right heading level.
        """
        if isinstance(element, Container) and not isinstance(element, (Section, Callout)):
            raise TypeError(f"Can't add a {type(element).__name__}; use extend() to merge its content")
        _relevel(element, self._level)
        self.children.append(element)
        return self

    def extend(
        self,
        source: Union["Container", Iterable[Element]],
        label_prefix: str = "",
    ) -> "Container":
        """Append copies of another report's, section's or callout's content
        (or of a list of elements), re-levelled to fit here.

        Copies are deep, so the same source can be merged into several
        places. Tables of contents and lists of figures or tables in a
        container source are skipped, since they already cover the report they
        end up in. ``label_prefix`` is
        prepended to every figure/table label in the copies and to the
        ``ref()`` cross-references that point to them, to keep labels unique
        when merging reports.
        """
        if label_prefix:
            _check_label(label_prefix + "x", "x")  # same rules as labels
        from_container = isinstance(source, Container)
        elements = source.children if isinstance(source, Container) else list(source)
        for element in elements:
            if from_container and isinstance(element, (TableOfContents, CaptionList)):
                continue
            element = copy.deepcopy(element)
            if from_container:
                _drop_tocs(element)
            if label_prefix:
                _prefix_labels(element, label_prefix)
            self.add(element)
        return self

    def section(self, title: TextLike, label: str = "", landscape: bool = False) -> "Section":
        """Add a nested section (usable as a context manager). ``label``
        lets :func:`~reportsmith.ref` refer to it ("Section 2.1").
        ``landscape=True`` puts it on landscape pages of its own."""
        section = Section(title, level=self._level + 1, label=label, landscape=landscape)
        self.children.append(section)
        return section

    def heading(self, content: TextLike, level: Optional[int] = None) -> "Container":
        """Add a heading. Level defaults to one below this container's title."""
        heading = Heading(content, level or min(self._level + 1, 6))
        # Default-levelled headings move with their container when re-levelled.
        heading._auto_level = level is None
        self.children.append(heading)
        return self

    def paragraph(self, content: TextLike) -> "Container":
        self.children.append(Paragraph(content))
        return self

    def quote(self, content: TextLike) -> "Container":
        self.children.append(Quote(content))
        return self

    def code(self, source: str, language: str = "") -> "Container":
        self.children.append(CodeBlock(source, language))
        return self

    def equation(self, tex: str, label: str = "") -> "Container":
        """Add a display :class:`Equation` written in TeX. A ``label`` numbers
        it and lets :func:`~reportsmith.ref` refer to it."""
        self.children.append(Equation(tex, label))
        return self

    def bullet_list(self, items: Sequence) -> "Container":
        self.children.append(ListElement(items, ordered=False))
        return self

    def numbered_list(self, items: Sequence, start: int = 1) -> "Container":
        """Add a numbered list, counting from ``start``."""
        self.children.append(ListElement(items, ordered=True, start=start))
        return self

    def definition_list(
        self, items: Union[Mapping[Any, Any], Sequence[Sequence[Any]]]
    ) -> "Container":
        """Add a :class:`DefinitionList` of ``(term, definition)`` pairs or a mapping."""
        self.children.append(DefinitionList(items))
        return self

    def task_list(self, items: Sequence[Sequence[Any]]) -> "Container":
        """Add a :class:`TaskList` of ``(done, text)`` pairs."""
        self.children.append(TaskList(items))
        return self

    def page_break(self) -> "Container":
        """Add a :class:`PageBreak`."""
        self.children.append(PageBreak())
        return self

    def table(
        self,
        headers: Sequence[TextLike],
        rows: Sequence[Sequence[TextLike]],
        caption: str = "",
        align: Optional[Sequence[str]] = None,
        label: str = "",
        widths: Optional[Sequence[float]] = None,
        striped: bool = False,
        footer: Optional[Sequence[Any]] = None,
        header_groups: Optional[Sequence[Any]] = None,
    ) -> "Container":
        """Add a :class:`Table`; cells may be :class:`Cell` objects for
        styling and merging."""
        self.children.append(
            Table(headers, rows, caption, align, label, widths, striped, footer, header_groups)
        )
        return self

    def table_from_records(
        self,
        records: Iterable[Mapping[Any, Any]],
        columns: Optional[Sequence[Any]] = None,
        **options: Any,
    ) -> "Container":
        """Add a table built from dicts; see :meth:`Table.from_records`."""
        self.children.append(Table.from_records(records, columns, **options))
        return self

    def table_from_csv(
        self,
        source: Union[str, Path, IO[str]],
        columns: Optional[Sequence[str]] = None,
        **options: Any,
    ) -> "Container":
        """Add a table read from CSV; see :meth:`Table.from_csv`."""
        self.children.append(Table.from_csv(source, columns, **options))
        return self

    def table_from_dataframe(
        self, df: Any, columns: Optional[Sequence[Any]] = None, **options: Any
    ) -> "Container":
        """Add a table built from a DataFrame; see :meth:`Table.from_dataframe`."""
        self.children.append(Table.from_dataframe(df, columns, **options))
        return self

    def figure(
        self,
        source: Union[str, Path, bytes, Any],
        caption: str = "",
        alt: str = "",
        label: str = "",
        width: Optional[float] = None,
        dpi: int = 200,
    ) -> "Container":
        """Add a :class:`Figure` (an image file, image bytes or a plot)."""
        self.children.append(Figure(source, caption, alt, label, width, dpi))
        return self

    def image(self, src: str, alt: str = "", title: str = "") -> "Container":
        self.children.append(Image(src, alt, title))
        return self

    def horizontal_rule(self) -> "Container":
        self.children.append(HorizontalRule())
        return self

    def raw(self, content: str, format: str = "both") -> "Container":
        self.children.append(Raw(content, format))
        return self

    def toc(self, title: Optional[str] = None, depth: int = 3) -> "Container":
        """Add a table of contents for the whole report."""
        self.children.append(TableOfContents(title, depth))
        return self

    def list_of_figures(self, title: Optional[str] = None) -> "Container":
        """Add a list of all captioned figures; see :class:`CaptionList`."""
        self.add(CaptionList("figure", title))
        return self

    def list_of_tables(self, title: Optional[str] = None) -> "Container":
        """Add a list of all captioned tables; see :class:`CaptionList`."""
        self.add(CaptionList("table", title))
        return self

    def markdown(self, text: str, math: bool = True) -> "Container":
        """Add content written in Markdown.

        Headings become nested sections of this container (plain headings in
        a callout), and everything else the matching element: paragraphs,
        lists, task lists, tables, code blocks, quotes, GitHub alerts,
        images, footnotes, rules, and ``$...$`` / ``$$...$$`` math
        (``math=False`` keeps dollar signs as text). HTML tags are shown as
        text, not passed through; use :meth:`raw` for those.
        """
        from .reader import add_markdown

        add_markdown(self, text, math=math)
        return self

    def callout(
        self, kind: str = "note", content: Optional[TextLike] = None, title: str = ""
    ) -> "Callout":
        """Add a callout box. ``content``, if given, becomes its first
        paragraph; returns the new callout (usable as a context manager) so
        more content can be added to it."""
        callout = Callout(kind, content, title, level=self._level)
        self.children.append(callout)
        return callout


class Section(Container):
    """A titled group of elements; nests to any depth.

    Supports ``with`` syntax purely for readable indentation — entering and
    exiting the context has no side effects.

    ``landscape=True`` turns the page sideways for the section, for wide
    tables and figures: it starts on a new page, and so does what follows it.
    It changes nothing in Markdown, in HTML on screen, or in a report whose
    pages are landscape already.
    """

    def __init__(self, title: TextLike, level: int = 1, label: str = "", landscape: bool = False):
        super().__init__()
        self.landscape = bool(landscape)
        self.title_parts: list[InlineContent] = normalize(title)
        self._level = min(level, 6)
        # Name for ref(); sections always have a title, so no caption needed.
        self.label = _check_label_format(label) if label else ""

    def __enter__(self) -> "Section":
        return self

    def __exit__(self, *exc_info) -> None:
        return None


CALLOUT_KINDS = ("note", "tip", "important", "warning", "caution")


class Callout(Container):
    """A highlighted box — note, tip, important, warning or caution —
    holding block content (paragraphs, lists, code, tables, ...).

    ``title`` defaults to the kind's label in the report's language
    ("Note", "Uwaga", ...). Supports ``with`` syntax
    like :class:`Section`. Callouts can't contain sections or a table of
    contents, so they never affect the document outline.
    """

    def __init__(
        self,
        kind: str = "note",
        content: Optional[TextLike] = None,
        title: str = "",
        level: int = 1,
    ):
        if kind not in CALLOUT_KINDS:
            raise ValueError(
                f"kind must be one of {', '.join(map(repr, CALLOUT_KINDS))}, got {kind!r}"
            )
        super().__init__()
        self.kind = kind
        self.title = title
        self._level = level  # headings inside default to the parent's child level
        if content is not None:
            self.paragraph(content)

    @property
    def display_title(self) -> str:
        return self.title or self.kind.capitalize()

    def add(self, element: Element) -> "Container":
        if isinstance(element, (Section, TableOfContents, CaptionList)):
            raise TypeError(f"A callout cannot contain a {type(element).__name__}")
        return super().add(element)

    def section(self, title: TextLike, label: str = "", landscape: bool = False) -> "Section":
        raise TypeError("A callout cannot contain sections; use heading() instead")

    def toc(self, title: Optional[str] = None, depth: int = 3) -> "Container":
        raise TypeError("A callout cannot contain a table of contents")

    def __enter__(self) -> "Callout":
        return self

    def __exit__(self, *exc_info) -> None:
        return None


# -- merging helpers ---------------------------------------------------------


def _relevel(element: Element, parent_level: int) -> None:
    """Fit a section/callout subtree under a container at ``parent_level``."""
    if isinstance(element, Section):
        element._level = min(parent_level + 1, 6)
    elif isinstance(element, Callout):
        element._level = parent_level
    elif isinstance(element, Heading) and getattr(element, "_auto_level", False):
        element.level = min(parent_level + 1, 6)
    if isinstance(element, (Section, Callout)):
        for child in element.children:
            _relevel(child, element._level)


def _drop_tocs(element: Element) -> None:
    if isinstance(element, Container):
        element.children = [c for c in element.children if not isinstance(c, (TableOfContents, CaptionList))]
        for child in element.children:
            _drop_tocs(child)


def _prefix_labels(element: Element, prefix: str) -> None:
    """Prefix figure/table labels, and the refs to them, in a subtree."""

    def fix(parts: list) -> list:
        return map_spans(
            parts, lambda s: [Inline("ref", s.text, prefix + s.href) if s.style == "ref" else s]
        )

    if isinstance(element, (Figure, Table, Section, Equation)) and element.label:
        element.label = prefix + element.label
    if isinstance(element, (Heading, Paragraph, Quote)):
        element.parts = fix(element.parts)
    elif isinstance(element, Section):
        element.title_parts = fix(element.title_parts)
    elif isinstance(element, ListElement):
        element.items = [item if isinstance(item, ListElement) else fix(item) for item in element.items]
        for item in element.items:
            if isinstance(item, ListElement):
                _prefix_labels(item, prefix)
    elif isinstance(element, Table):
        element.headers = [fix(h) for h in element.headers]
        element.header_groups = [(j, fix(parts), n) for j, parts, n in element.header_groups]
        element.rows = [[fix(cell) for cell in row] for row in element.rows]
        if element.footer is not None:
            element.footer = [fix(cell) for cell in element.footer]
    elif isinstance(element, DefinitionList):
        element.items = [(fix(term), fix(definition)) for term, definition in element.items]
    elif isinstance(element, TaskList):
        element.items = [(done, fix(text)) for done, text in element.items]
    if isinstance(element, Container):
        for child in element.children:
            _prefix_labels(child, prefix)
