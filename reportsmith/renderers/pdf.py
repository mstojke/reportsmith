"""PDF renderer — renders a Report to PDF via the optional fpdf2 dependency.

fpdf2 is imported lazily inside :meth:`PdfRenderer.render`, so importing this
module (and the reportsmith package) works without it; only actually rendering
a PDF requires ``pip install reportsmith[pdf]``.

Unicode: the PDF core fonts (Helvetica/Courier) only cover Latin-1, so the
renderer probes for a system TrueType family (Arial/Segoe UI on Windows,
DejaVu on Linux, Arial on macOS) and embeds it when found. Without one,
unsupported characters degrade to ``?`` instead of crashing. Pass explicit
font paths to control the typeface.
"""

from __future__ import annotations

import io
import logging
import re
import os
import warnings
from typing import TYPE_CHECKING, Iterable, Optional, Sequence, Union

from ..elements import (
    Callout,
    CaptionList,
    CellStyle,
    CodeBlock,
    Element,
    Figure,
    Heading,
    HorizontalRule,
    Image,
    ListElement,
    DefinitionList,
    Equation,
    TaskList,
    PageBreak,
    Paragraph,
    Quote,
    Raw,
    Section,
    Table,
    TableOfContents,
)
from ..colors import to_rgb
from ..equations import SCRIPT_FALLBACK, render_equation, tex_to_unicode, to_latin1
from ..highlight import pdf_tokens, require_pygments
from ..inline import Inline, InlineContent
from ..labels import callout_title, caption_list_title, labels_for, toc_title
from ..numbering import Numbering, kind_of, listed_kinds
from ..page import segments
from ..theme import Theme, find_font
from .docx import image_size, svg_size
from ..toc import collect_entries, find_tocs, plain_text

if TYPE_CHECKING:
    from ..report import Report

PAGE_MARGIN = 18  # mm, unless the report sets its own
BODY_SIZE = 11
_HEADING_SIZES = {1: 20, 2: 16, 3: 13.5, 4: 12, 5: 11, 6: 10.5}
_TOC_TITLE_H = 10  # mm
_TOC_ROW_H = 7
_TOC_INDENT = 6
_TOC_PAGE_W = 12  # width of the page-number column
# Placeholder fpdf2 replaces with the total page count when the PDF is output.
_PAGES_ALIAS = "{nb}"

_TEXT = (31, 41, 55)
_MUTED = (107, 114, 128)
_ACCENT = (29, 78, 216)
_BORDER = (183, 189, 196)
_CODE_BG = (243, 244, 246)
_STRIPE = (248, 249, 251)
_CALLOUT_COLORS = {
    "note": (29, 78, 216),
    "tip": (21, 128, 61),
    "important": (124, 58, 237),
    "warning": (180, 83, 9),
    "caution": (185, 28, 28),
}
_SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_SUBSCRIPT = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
# fpdf2 markdown markers for styled spans in table cells.
_CELL_MARKERS = {"bold": "**", "italic": "__", "strike": "~~"}
# Link text fpdf2's markdown link pattern accepts: no brackets.
_LINKABLE = re.compile(r"[^\[\]]+")
# A run of backslashes followed by a markdown marker, or any other run.
_MD_ESCAPE_RE = re.compile(r"(\\*)(\*\*|__|~~|--)|(\\+)")


def _fpdf_halves_backslashes() -> bool:
    """Whether fpdf2 treats backslashes outside markers as escapes (2.8.6+)."""
    try:
        from fpdf import FPDF_VERSION
    except ImportError:  # fpdf2 not installed: the PDF renderer can't run anyway
        return True
    version = tuple(int(part) for part in re.findall(r"\d+", FPDF_VERSION)[:3])
    return version >= (2, 8, 6)


_FPDF_HALVES_BACKSLASHES = _fpdf_halves_backslashes()

_WIN_FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_MAC_FONTS = "/System/Library/Fonts/Supplemental"
_DEJAVU = "/usr/share/fonts/truetype/dejavu"

# (regular, bold, italic, bold-italic) quadruples, first complete one wins.
_BODY_FONT_CANDIDATES = [
    tuple(os.path.join(_WIN_FONTS, f) for f in ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf")),
    tuple(os.path.join(_WIN_FONTS, f) for f in ("segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf")),
    tuple(os.path.join(_DEJAVU, f) for f in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf")),
    tuple(os.path.join(_MAC_FONTS, f) for f in ("Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf", "Arial Bold Italic.ttf")),
]
_MONO_FONT_CANDIDATES = [
    tuple(os.path.join(_WIN_FONTS, f) for f in ("consola.ttf", "consolab.ttf", "consolai.ttf", "consolaz.ttf")),
    tuple(os.path.join(_DEJAVU, f) for f in ("DejaVuSansMono.ttf", "DejaVuSansMono-Bold.ttf", "DejaVuSansMono-Oblique.ttf", "DejaVuSansMono-BoldOblique.ttf")),
    tuple(os.path.join(_MAC_FONTS, f) for f in ("Courier New.ttf", "Courier New Bold.ttf", "Courier New Italic.ttf", "Courier New Bold Italic.ttf")),
]


def _find_fonts(candidates, override, family: Optional[str] = None) -> Optional[tuple]:
    if override is not None:
        return tuple(override) if override else None
    if family is not None:
        files = find_font(family)
        if files is not None:
            return files
        warnings.warn(
            f"The theme's font {family!r} isn't installed as TrueType files, so the PDF uses a "
            "default font; to_pdf(fonts=...) / to_pdf(mono_fonts=...) take font files",
            stacklevel=2,
        )
    for quad in candidates:
        if all(os.path.isfile(p) for p in quad):
            return quad
    return None


class PdfRenderer:
    """Renders a Report to a PDF document (A4 unless the report sets a page).

    :param fonts: optional (regular, bold, italic, bold-italic) TTF paths for
        body text; ``None`` uses the font of the report's theme, or else
        auto-detects a system family; ``()`` forces the Latin-1 core
        Helvetica.
    :param mono_fonts: same, for code; falls back to core Courier.
    """

    def __init__(
        self,
        fonts: Optional[Sequence[str]] = None,
        mono_fonts: Optional[Sequence[str]] = None,
        highlight: bool = False,
    ):
        self._fonts = fonts
        self._mono_fonts = mono_fonts
        self.highlight = highlight
        if highlight:
            require_pygments()
        self.unicode = False
        self.body_family = "helvetica"
        self.mono_family = "courier"
        self._accent = _ACCENT
        self._heading_color = _TEXT

    def render(self, report: "Report") -> bytes:
        self._caption_pages: dict[int, int] = {}  # id(figure/table) -> page
        if listed_kinds(report):
            # Lists of figures and tables show page numbers that are only
            # known at the end. Their length doesn't depend on them, so a
            # first run finds the pages and a second one shows them.
            self._render(report)
        return self._render(report)

    def _render(self, report: "Report") -> bytes:
        try:
            from fpdf import FPDF
        except ImportError:
            raise ImportError(
                "PDF export requires the optional dependency fpdf2. "
                "Install it with: pip install reportsmith[pdf]"
            ) from None

        renderer = self

        class _Document(FPDF):
            # fpdf2 calls these for every page.
            def header(self) -> None:
                renderer._page_band(self, report, report.header, top=True)

            def footer(self) -> None:
                renderer._page_band(self, report, report.footer, top=False)

        page = report.page
        top, right, bottom, left = page.box(PAGE_MARGIN)
        theme = report.theme
        self._accent = to_rgb(theme.accent) if theme.accent else _ACCENT
        self._heading_color = to_rgb(theme.heading_color) if theme.heading_color else _TEXT

        pdf = _Document(format="A4" if page.is_default_size else page.dimensions)
        pdf.alias_nb_pages(_PAGES_ALIAS)
        pdf.set_margins(left, top, right)
        pdf.set_auto_page_break(True, margin=bottom)
        self._setup_fonts(pdf, theme)
        # fpdf2 supports one TOC per document, so only the first is rendered.
        self._numbering = Numbering(report)
        self._labels = labels_for(report)
        self._toc = next(find_tocs(report), None)
        self._toc_title = toc_title(self._toc, self._labels) if self._toc else ""
        self._toc_entries = (
            collect_entries(report, self._toc.depth, self._numbering) if self._toc else []
        )
        self._toc_ids = {id(entry.element) for entry in self._toc_entries}
        self._toc_targets: dict[int, tuple[int, int]] = {}  # id -> (link, page)
        self._footnotes: list[tuple[str, int]] = []  # (text, link)
        self._ref_links: dict[str, int] = {}  # label -> fpdf link id
        self._item_links: dict[int, int] = {}  # id(figure/table) -> fpdf link id
        self._listed = listed_kinds(report)
        self._landscape = not page.is_portrait  # already sideways
        self._turn_back = False  # a landscape section ended: what follows needs a page
        self._footer_done = False
        pdf.add_page()
        from .. import __version__

        pdf.set_title(report.title)
        if report.author:
            pdf.set_author(report.author)
        if report.description:
            pdf.set_subject(report.description)
        if report.keywords:
            pdf.set_keywords(", ".join(report.keywords))
        if report.language:
            pdf.set_lang(report.language)
        pdf.set_creator(f"reportsmith {__version__}")
        if report.cover is not None:
            self._cover(pdf, report)
            pdf.add_page(same=True)
        else:
            self._title_block(pdf, report)
        for child in report.children:
            self._element(pdf, child)
        if self._footnotes:
            self._after_landscape(pdf)
            self._endnotes(pdf)
        return bytes(pdf.output())

    # -- setup -----------------------------------------------------------

    def _setup_fonts(self, pdf, theme: Theme) -> None:
        # fontTools logs a benign warning per unsupported table when
        # subsetting system fonts (e.g. Arial's MERG table); silence it.
        logging.getLogger("fontTools.subset").setLevel(logging.ERROR)
        # Links in table cells (rendered from markdown) match body links.
        # fpdf2 < 2.8.6 needs a colour object here, not an (r, g, b) tuple;
        # set_text_color() builds one portably.
        pdf.set_text_color(*self._accent)
        pdf.MARKDOWN_LINK_COLOR = pdf.text_color
        pdf.set_text_color(*_TEXT)
        body = _find_fonts(_BODY_FONT_CANDIDATES, self._fonts, theme.font)
        if body:
            for style, path in zip(("", "B", "I", "BI"), body):
                pdf.add_font("rsbody", style, path)
            self.body_family, self.unicode = "rsbody", True
        mono = _find_fonts(_MONO_FONT_CANDIDATES, self._mono_fonts, theme.mono_font)
        if mono:
            for style, path in zip(("", "B", "I", "BI"), mono):
                pdf.add_font("rsmono", style, path)
            self.mono_family = "rsmono"

    def _t(self, text: str) -> str:
        # Core fonts are Latin-1 only; degrade unsupported chars to '?'.
        if self.unicode:
            return text
        return text.encode("latin-1", "replace").decode("latin-1")

    def _page_band(self, pdf, report: "Report", band, top: bool) -> None:
        """Draw a running header (top) or footer (bottom) on the current page."""
        if band is None or (not top and self._footer_done) or (pdf.page_no() == 1 and (top or report.cover is not None)):
            # The first page has the title block instead of a header; a
            # cover page has neither header nor footer.
            return
        x, y_before = pdf.get_x(), pdf.get_y()
        pdf.set_font(self.body_family, "", 8.5)
        pdf.set_text_color(*_MUTED)
        y = pdf.t_margin / 2 if top else pdf.h - pdf.b_margin + min(6, pdf.b_margin / 3)
        for text, align in zip(band, "LCR"):
            if not text:
                continue
            filled = "".join(
                str(pdf.page_no()) if kind == "page" else _PAGES_ALIAS if kind == "pages" else value
                for kind, value in segments(text, report)
            )
            pdf.set_xy(pdf.l_margin, y)
            pdf.cell(pdf.epw, 5, self._t(filled), align=align)
        if top:
            pdf.set_xy(pdf.l_margin, pdf.t_margin)  # content starts below the header
        else:
            # Leave the cursor where it was: the TOC, drawn last into its
            # reserved page, starts from it.
            pdf.set_xy(x, y_before)

    def _title_block(self, pdf, report: "Report") -> None:
        pdf.set_text_color(*self._heading_color)
        pdf.set_font(self.body_family, "B", 22)
        pdf.multi_cell(0, 10, self._t(report.title), new_x="LMARGIN", new_y="NEXT")
        if report.subtitle:
            pdf.set_font(self.body_family, "I", 12)
            pdf.set_text_color(*_MUTED)
            pdf.multi_cell(0, 7, self._t(report.subtitle), new_x="LMARGIN", new_y="NEXT")
        meta = " · ".join(x for x in (report.author, report.date) if x)
        if meta:
            pdf.set_font(self.body_family, "", 10)
            pdf.set_text_color(*_MUTED)
            pdf.multi_cell(0, 6, self._t(meta), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.set_draw_color(*_BORDER)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(6)

    def _cover(self, pdf, report: "Report") -> None:
        """Draw the cover on the first page: logo and organization at the
        top, the title a third of the way down, the note at the foot."""
        cover = report.cover
        assert cover is not None
        pdf.set_y(pdf.t_margin + 10)
        if cover.logo is not None:
            logo = cover.logo
            try:
                source, w = self._picture(logo, pdf.epw * (logo.width or 1), pdf.eph * 0.4)
                pdf.image(source, x=pdf.l_margin + (pdf.epw - w) / 2, w=w)
            except Exception:
                pdf.set_font(self.body_family, "I", 10)
                pdf.set_text_color(*_MUTED)
                name = self._labels["logo"]
                shown = f"[{name}: {logo.source}]" if logo.kind == "path" else f"[{name}]"
                pdf.multi_cell(0, 6, self._t(shown), align="C", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(6)
        if cover.organization:
            pdf.set_font(self.body_family, "B", 13)
            pdf.set_text_color(*_MUTED)
            pdf.multi_cell(0, 7, self._t(cover.organization), align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(max(pdf.get_y() + 12, pdf.h * 0.36))
        pdf.set_text_color(*self._heading_color)
        pdf.set_font(self.body_family, "B", 30)
        pdf.multi_cell(0, 13, self._t(report.title), align="C", new_x="LMARGIN", new_y="NEXT")
        if report.subtitle:
            pdf.ln(3)
            pdf.set_font(self.body_family, "", 15)
            pdf.set_text_color(*_MUTED)
            pdf.multi_cell(0, 8, self._t(report.subtitle), align="C", new_x="LMARGIN", new_y="NEXT")
        meta = [x for x in (report.author, report.date) if x]
        if meta:
            pdf.ln(10)
            pdf.set_draw_color(*self._accent)
            pdf.set_line_width(0.8)
            pdf.line(pdf.w / 2 - 15, pdf.get_y(), pdf.w / 2 + 15, pdf.get_y())
            pdf.set_line_width(0.2)
            pdf.ln(10)
            pdf.set_font(self.body_family, "", 12)
            pdf.set_text_color(*_TEXT)
            for line in meta:
                pdf.multi_cell(0, 7, self._t(line), align="C", new_x="LMARGIN", new_y="NEXT")
        if cover.note:
            pdf.set_font(self.body_family, "", 9)
            pdf.set_text_color(*_MUTED)
            pdf.set_y(pdf.h - pdf.b_margin - 6)
            pdf.cell(0, 5, self._t(cover.note), align="C")
        pdf.set_text_color(*_TEXT)

    # -- elements --------------------------------------------------------

    def _start_landscape(self, pdf) -> None:
        self._turn_back = False
        if pdf.get_y() <= pdf.t_margin + 0.01 and pdf.page_no() > 1:
            # On a page that is still empty (after a page break, the cover or
            # the table of contents): put the landscape one in its place. The
            # page before it already has its footer.
            del pdf.pages[pdf.page]
            pdf.page -= 1
            self._footer_done = True
        pdf.add_page(orientation="landscape")
        self._footer_done = False

    def _after_landscape(self, pdf) -> None:
        if self._turn_back:
            self._turn_back = False
            pdf.add_page(orientation="portrait")

    def _element(self, pdf, el: Element) -> None:
        if isinstance(el, Section) and el.landscape and not self._landscape:
            self._start_landscape(pdf)
            self._landscape = True
            self._element(pdf, el)
            self._landscape = False
            self._turn_back = True
            return
        if isinstance(el, Raw) or (isinstance(el, CaptionList) and not self._numbering.captioned[el.kind]):
            return
        if self._turn_back:
            self._after_landscape(pdf)
            if isinstance(el, PageBreak):
                return
        if isinstance(el, Section):
            self._keep_with_next(pdf)
            # PDF outline (bookmarks): top-level sections at outline level 0.
            number = self._numbering.section_number(el)
            title = self._plain(el.title_parts)
            pdf.start_section(self._t(f"{number} {title}" if number else title), level=el._level - 2)
            self._mark_toc_target(pdf, el)
            if el.label:
                pdf.set_link(self._ref_link(pdf, el.label), y=pdf.get_y(), page=pdf.page_no())
            self._heading(pdf, self._numbered(el, el.title_parts), el._level)
            for child in el.children:
                self._element(pdf, child)
        elif isinstance(el, Heading):
            self._keep_with_next(pdf)
            self._mark_toc_target(pdf, el)
            self._heading(pdf, self._numbered(el, el.parts), el.level)
        elif isinstance(el, Paragraph):
            self._write_parts(pdf, el.parts, BODY_SIZE)
            pdf.ln(BODY_SIZE * 0.55)
            pdf.ln(1.5)
        elif isinstance(el, Quote):
            self._quote(pdf, el)
        elif isinstance(el, Equation):
            self._equation(pdf, el)
        elif isinstance(el, CodeBlock) and self.highlight and (runs := pdf_tokens(el.source, el.language)):
            self._highlighted_code(pdf, runs)
        elif isinstance(el, CodeBlock):
            pdf.set_font(self.mono_family, "", 9.5)
            pdf.set_text_color(*_TEXT)
            pdf.set_fill_color(*_CODE_BG)
            pdf.multi_cell(0, 5, self._t(el.source), fill=True, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2.5)
        elif isinstance(el, DefinitionList):
            self._definitions(pdf, el)
        elif isinstance(el, TaskList):
            self._tasks(pdf, el)
        elif isinstance(el, PageBreak):
            # Skip it at the very top of a page, to avoid a blank page.
            if pdf.get_y() > pdf.t_margin + 0.01:
                pdf.add_page(same=True)
        elif isinstance(el, ListElement):
            root = pdf.l_margin
            self._list_items(pdf, el, root, 0)
            pdf.set_left_margin(root)
            pdf.ln(1.5)
        elif isinstance(el, Table):
            self._table(pdf, el)
        elif isinstance(el, Figure):
            self._figure(pdf, el)
        elif isinstance(el, Image):
            self._image(pdf, el)
        elif isinstance(el, HorizontalRule):
            pdf.ln(2)
            pdf.set_draw_color(*_BORDER)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(4)
        elif isinstance(el, CaptionList):
            self._caption_list(pdf, el)
        elif isinstance(el, Callout):
            self._callout(pdf, el)
        elif isinstance(el, TableOfContents):
            if el is self._toc:
                # The TOC is drawn after the rest of the document, once page
                # numbers are known, into pages reserved here.
                self._toc_start = pdf.page_no()
                self._toc_pages = self._toc_page_count(pdf)
                pdf.insert_toc_placeholder(self._render_toc, pages=self._toc_pages)
        else:
            raise TypeError(f"Cannot render element of type {type(el).__name__}")

    # -- table of contents -----------------------------------------------

    def _mark_toc_target(self, pdf, el: Element) -> None:
        if id(el) in self._toc_ids:
            link = pdf.add_link()
            pdf.set_link(link, y=pdf.get_y(), page=pdf.page_no())
            self._toc_targets[id(el)] = (link, pdf.page_no())

    def _toc_page_count(self, pdf) -> int:
        # Must mirror the pagination in _render_toc exactly: fpdf2 raises if
        # the TOC ends on any page other than the last one reserved.
        y, pages = pdf.get_y(), 1

        def advance(h: float) -> None:
            nonlocal y, pages
            if y + h > pdf.page_break_trigger:
                pages += 1
                y = pdf.t_margin
            y += h

        assert self._toc is not None  # only called while rendering a TOC
        if self._toc_title:
            advance(_TOC_TITLE_H)
            y += 2
        for _ in self._toc_entries:
            advance(_TOC_ROW_H)
        return pages

    def _render_toc(self, pdf, outline) -> None:
        def make_room(h: float) -> None:
            if pdf.get_y() + h > pdf.page_break_trigger:
                pdf.add_page(same=True)

        assert self._toc is not None
        pdf.set_x(pdf.l_margin)  # fpdf2 restores only the y of the reserved space
        pdf.set_text_color(*_TEXT)
        if self._toc_title:
            make_room(_TOC_TITLE_H)
            pdf.set_font(self.body_family, "B", _HEADING_SIZES[2])
            pdf.cell(0, _TOC_TITLE_H, self._t(self._toc_title), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        for entry in self._toc_entries:
            make_room(_TOC_ROW_H)
            link, page = self._toc_targets.get(id(entry.element), ("", 0))
            indent = _TOC_INDENT * (entry.depth - 1)
            name_w = pdf.epw - indent - _TOC_PAGE_W
            pdf.set_font(self.body_family, "B" if entry.depth == 1 else "", BODY_SIZE)
            text = plain_text(entry.parts)
            name = self._fit(pdf, self._t(f"{entry.number} {text}" if entry.number else text), name_w - 2)
            pdf.set_x(pdf.l_margin + indent)
            pdf.cell(name_w, _TOC_ROW_H, name, link=link)
            pdf.cell(_TOC_PAGE_W, _TOC_ROW_H, str(page or ""), align="R", link=link,
                     new_x="LMARGIN", new_y="NEXT")
        while pdf.page_no() < self._toc_start + self._toc_pages - 1:
            pdf.add_page(same=True)

    def _caption_list(self, pdf, el: CaptionList) -> None:
        def make_room(h: float) -> None:
            if pdf.get_y() + h > pdf.page_break_trigger:
                pdf.add_page(same=True)

        title = caption_list_title(el, self._labels)
        if title:
            make_room(_TOC_TITLE_H + 2 + _TOC_ROW_H)
            pdf.set_text_color(*_TEXT)
            pdf.set_font(self.body_family, "B", _HEADING_SIZES[2])
            pdf.cell(0, _TOC_TITLE_H, self._t(title), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        for item in self._numbering.captioned[el.kind]:
            make_room(_TOC_ROW_H)
            pdf.set_text_color(*_TEXT)
            pdf.set_font(self.body_family, "", BODY_SIZE)
            link = self._item_link(pdf, item)
            name_w = pdf.epw - _TOC_PAGE_W
            text = self._t(f"{self._numbering.caption_label(item)}: {item.caption}")
            pdf.set_x(pdf.l_margin)
            pdf.cell(name_w, _TOC_ROW_H, self._fit(pdf, text, name_w - 2), link=link)
            page = self._caption_pages.get(id(item), "")
            pdf.cell(_TOC_PAGE_W, _TOC_ROW_H, str(page), align="R", link=link,
                     new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

    def _item_link(self, pdf, el: "Figure | Table") -> int:
        if id(el) not in self._item_links:
            self._item_links[id(el)] = pdf.add_link()
        return self._item_links[id(el)]

    def _fit(self, pdf, text: str, width: float) -> str:
        """Truncate ``text`` with an ellipsis so it fits on one line."""
        if pdf.get_string_width(text) <= width:
            return text
        ellipsis = "…" if self.unicode else "..."
        while text and pdf.get_string_width(text + ellipsis) > width:
            text = text[:-1]
        return text.rstrip() + ellipsis

    def _callout(self, pdf, el: Callout) -> None:
        color = _CALLOUT_COLORS[el.kind]
        root = pdf.l_margin
        self._keep_with_next(pdf)
        pdf.ln(1)
        start_page, start_y = pdf.page_no(), pdf.get_y()
        pdf.set_left_margin(root + 5)
        pdf.set_x(root + 5)
        pdf.set_font(self.body_family, "B", BODY_SIZE)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, 6.5, self._t(callout_title(el, self._labels)), new_x="LMARGIN", new_y="NEXT")
        for child in el.children:
            self._element(pdf, child)
        end_page, end_y = pdf.page_no(), pdf.get_y()
        pdf.set_left_margin(root)
        # The coloured bar runs down the left edge, continuing across page
        # breaks: go back to each page the callout touched and draw on it.
        for page in range(start_page, end_page + 1):
            pdf.page = page
            # fpdf2 only writes colour/width when they change, and a revisited
            # page's stream may hold other values, so force both to be written.
            pdf.set_draw_color(*(255 - c for c in color))
            pdf.set_draw_color(*color)
            pdf.set_line_width(0.5)
            pdf.set_line_width(1)
            top = start_y if page == start_page else pdf.t_margin
            bottom = end_y if page == end_page else pdf.h - pdf.b_margin
            pdf.line(root + 1.5, top, root + 1.5, bottom)
        pdf.page = end_page
        pdf.set_line_width(0.2)
        pdf.set_y(end_y)
        pdf.ln(2)

    def _numbered(self, el: "Section | Heading", parts: list[InlineContent]) -> list[InlineContent]:
        number = self._numbering.section_number(el)
        prefix: list[InlineContent] = [f"{number} "] if number else []
        return prefix + parts

    def _keep_with_next(self, pdf) -> None:
        # Avoid a heading orphaned at the bottom of a page.
        if pdf.get_y() > max(pdf.page_break_trigger - 30, pdf.t_margin + 0.01):
            pdf.add_page(same=True)

    def _heading(self, pdf, parts: list[InlineContent], level: int) -> None:
        size = _HEADING_SIZES[level]
        pdf.ln(2.5)
        self._write_parts(pdf, parts, size, base_style="B", color=self._heading_color)
        pdf.ln(size * 0.55)
        pdf.ln(2)

    def _quote(self, pdf, el: Quote) -> None:
        root = pdf.l_margin
        pdf.set_left_margin(root + 6)
        pdf.set_x(root + 6)
        page_before, y_before = pdf.page_no(), pdf.get_y()
        self._write_parts(pdf, el.parts, BODY_SIZE, base_style="I", color=_MUTED)
        pdf.ln(BODY_SIZE * 0.55)
        if pdf.page_no() == page_before:
            pdf.set_draw_color(*_BORDER)
            pdf.set_line_width(0.8)
            pdf.line(root + 2, y_before, root + 2, pdf.get_y())
            pdf.set_line_width(0.2)
        pdf.set_left_margin(root)
        pdf.ln(1.5)

    def _highlighted_code(self, pdf, runs) -> None:
        # Drawn line by line, so the shaded background follows page breaks:
        # each source line gets a background box as tall as it wraps to.
        line_h = 5
        lines: list[list] = [[]]
        for text, rgb, style in runs:
            for i, piece in enumerate(text.split("\n")):
                if i:
                    lines.append([])
                if piece:
                    lines[-1].append((piece, rgb, style))
        for line in lines:
            pdf.set_font(self.mono_family, "", 9.5)
            plain = self._t("".join(piece for piece, _, _ in line)) or " "
            wrapped = pdf.multi_cell(0, line_h, plain, dry_run=True, output="LINES")
            height = line_h * len(wrapped)
            if pdf.get_y() + height > pdf.page_break_trigger:
                pdf.add_page(same=True)
            y = pdf.get_y()
            pdf.set_fill_color(*_CODE_BG)
            pdf.rect(pdf.l_margin, y, pdf.epw, height, style="F")
            root = pdf.l_margin
            # Wrapped continuation lines start at the same inset as the first.
            pdf.set_left_margin(root + pdf.c_margin)
            pdf.set_xy(root + pdf.c_margin, y)
            for piece, rgb, style in line:
                pdf.set_font(self.mono_family, style, 9.5)
                pdf.set_text_color(*(rgb or _TEXT))
                pdf.write(line_h, self._t(piece))
            pdf.set_left_margin(root)
            pdf.set_xy(root, y + height)
        pdf.set_text_color(*_TEXT)
        pdf.ln(2.5)

    def _definitions(self, pdf, el: DefinitionList) -> None:
        root = pdf.l_margin
        for term, definition in el.items:
            self._write_parts(pdf, term, BODY_SIZE, base_style="B")
            pdf.ln(BODY_SIZE * 0.55)
            pdf.set_left_margin(root + 6)
            pdf.set_x(root + 6)
            self._write_parts(pdf, definition, BODY_SIZE)
            pdf.ln(BODY_SIZE * 0.55)
            pdf.set_left_margin(root)
            pdf.ln(1.5)
        if el.items:
            pdf.ln(1)

    def _tasks(self, pdf, el: TaskList) -> None:
        root = pdf.l_margin
        h = BODY_SIZE * 0.55
        box = 3.2
        for done, text in el.items:
            if pdf.get_y() + h > pdf.page_break_trigger:
                pdf.add_page(same=True)
            # Boxes are drawn, not typed: ☐/☒ glyphs are missing from many fonts.
            x, y = root + 0.5, pdf.get_y() + (h - box) / 2
            pdf.set_draw_color(*_TEXT)
            pdf.set_line_width(0.3)
            pdf.rect(x, y, box, box)
            if done:
                pdf.line(x + 0.6, y + 1.7, x + 1.35, y + 2.5)
                pdf.line(x + 1.35, y + 2.5, x + 2.7, y + 0.7)
            pdf.set_line_width(0.2)
            pdf.set_left_margin(root + 6)
            pdf.set_x(root + 6)
            self._write_parts(pdf, text, BODY_SIZE)
            pdf.ln(h)
            pdf.set_left_margin(root)
        if el.items:
            pdf.ln(1.5)

    def _list_items(self, pdf, el: ListElement, root: float, depth: int) -> None:
        counter = el.start - 1
        for item in el.items:
            if isinstance(item, ListElement):
                self._list_items(pdf, item, root, depth + 1)
            else:
                counter += 1
                bullet = "\u2022" if self.unicode else "-"
                marker = f"{counter}." if el.ordered else bullet
                pdf.set_left_margin(root + 6 * depth)
                pdf.set_x(root + 6 * depth)
                pdf.set_font(self.body_family, "", BODY_SIZE)
                pdf.set_text_color(*_TEXT)
                pdf.write(BODY_SIZE * 0.55, f"{marker} ")
                self._write_parts(pdf, item, BODY_SIZE)
                pdf.ln(BODY_SIZE * 0.55)

    def _equation(self, pdf, el: Equation) -> None:
        """A display equation: typeset by matplotlib's mathtext when it can
        be, else approximated in Unicode text; centred, with "(n)" at the
        right margin when numbered."""
        number = self._numbering.equation_number(el)
        tag_w = 14 if number else 0
        rendered = render_equation(el.tex, size=BODY_SIZE * 1.15)
        pdf.ln(1.5)
        if rendered is not None:
            data, width_pt, height_pt = rendered
            w, h = width_pt * 25.4 / 72, height_pt * 25.4 / 72
            room = pdf.epw - 2 * tag_w
            if w > room:  # too wide: scale down to fit
                w, h = room, h * room / w
            if pdf.get_y() + h > pdf.page_break_trigger:
                pdf.add_page(same=True)
            self._mark_equation(pdf, el)
            top = pdf.get_y()
            pdf.image(io.BytesIO(data), x=pdf.l_margin + (pdf.epw - w) / 2, y=top, w=w, h=h)
        else:
            text = self._math_text(pdf, el.tex, BODY_SIZE + 1)
            pdf.set_text_color(*_TEXT)
            h = 7
            if pdf.get_y() + h > pdf.page_break_trigger:
                pdf.add_page(same=True)
            self._mark_equation(pdf, el)
            top = pdf.get_y()
            pdf.set_xy(pdf.l_margin + tag_w, top)
            pdf.cell(pdf.epw - 2 * tag_w, h, text, align="C")
        if number:
            pdf.set_font(self.body_family, "", BODY_SIZE)
            pdf.set_text_color(*_TEXT)
            pdf.set_xy(pdf.l_margin, top + h / 2 - 3)
            pdf.cell(pdf.epw, 6, f"({number})", align="R")
        pdf.set_xy(pdf.l_margin, top + h)
        pdf.ln(3)

    def _mark_equation(self, pdf, el: Equation) -> None:
        if el.label:
            pdf.set_link(self._ref_link(pdf, el.label), y=pdf.get_y(), page=pdf.page_no())

    def _math_text(self, pdf, tex: str, size: Optional[float] = None, style: str = "") -> str:
        """Math as Unicode text; super/subscript characters the current font
        lacks are spelled out ("x^2"). With ``size``, the body font is set
        first."""
        if size is not None:
            pdf.set_font(self.body_family, style, size)
        text = tex_to_unicode(tex)
        if not self.unicode:
            return to_latin1(text)  # core fonts
        missing = {c for c in text if c in SCRIPT_FALLBACK and not self._has_glyphs(pdf, c)}
        return "".join(SCRIPT_FALLBACK[c] if c in missing else c for c in text)

    def _ref_link(self, pdf, label: str) -> int:
        # Created on first use, so references may come before their target.
        if label not in self._ref_links:
            self._ref_links[label] = pdf.add_link()
        return self._ref_links[label]

    def _mark_target(self, pdf, el: "Figure | Table") -> None:
        if el.label:
            pdf.set_link(self._ref_link(pdf, el.label), y=pdf.get_y(), page=pdf.page_no())
        if kind_of(el) in self._listed and el.caption:
            pdf.set_link(self._item_link(pdf, el), y=pdf.get_y(), page=pdf.page_no())

    def _caption(self, pdf, el: "Figure | Table", align: str = "L") -> None:
        pdf.ln(1)
        pdf.set_text_color(*_MUTED)
        pdf.set_font(self.body_family, "I", 9)
        text = f"**{self._numbering.caption_label(el)}:** {self._md_escape(el.caption)}"
        pdf.multi_cell(0, 5, self._t(text), align=align, markdown=True, new_x="LMARGIN", new_y="NEXT")
        self._caption_pages[id(el)] = pdf.page_no()

    @staticmethod
    def _picture(el: Figure, width: float, room: float) -> tuple[Union[str, io.BytesIO], float]:
        """A figure's image for fpdf2, and the width to draw it at: ``width``,
        or less when it would then be taller than ``room`` (as pictures
        filling a landscape page often are)."""
        data, fmt = el.image_data("png")
        size = svg_size(data) if fmt == "svg" else image_size(data, fmt)
        if size and all(size):
            width = min(width, room * size[0] / size[1])
        return (str(el.source) if el.kind == "path" else io.BytesIO(data)), width

    def _figure(self, pdf, el: Figure) -> None:
        self._mark_target(pdf, el)
        # Leave room for the caption on the same page.
        room = pdf.eph - (12 if el.caption else 0)
        try:
            source, w = self._picture(el, pdf.epw * (el.width or 1), room)
            page = pdf.page_no()
            pdf.image(source, x=pdf.l_margin + (pdf.epw - w) / 2, w=w)
            if pdf.page_no() != page:  # it didn't fit below the text before it
                y = pdf.get_y()
                pdf.set_y(pdf.t_margin)
                self._mark_target(pdf, el)
                pdf.set_y(y)
        except Exception:
            # Missing/unreadable file: render a placeholder, keep going.
            pdf.set_font(self.body_family, "I", 10)
            pdf.set_text_color(*_MUTED)
            missing = el.alt or (str(el.source) if el.kind == "path" else "")
            name = self._labels["figure"]
            pdf.multi_cell(0, 6, self._t(f"[{name}: {missing}]" if missing else f"[{name}]"),
                           new_x="LMARGIN", new_y="NEXT")
        if el.caption:
            self._caption(pdf, el, align="C")
        pdf.ln(2.5)

    @staticmethod
    def _md_escape(text: str) -> str:
        """Escape text for fpdf2's markdown so it is shown literally.

        k backslashes before a marker become 2k+1 (k literal backslashes and
        a literal marker) in every fpdf2 version. Backslashes elsewhere are
        halved by fpdf2 >= 2.8.6 but kept as-is by older versions, so they
        are only doubled for the newer ones.
        """

        def replace(match: "re.Match[str]") -> str:
            backslashes, marker, other = match.groups()
            if marker:
                return "\\" * (2 * len(backslashes) + 1) + marker
            return other * 2 if _FPDF_HALVES_BACKSLASHES else other

        return _MD_ESCAPE_RE.sub(replace, text)

    def _table(self, pdf, el: Table) -> None:
        self._mark_target(pdf, el)
        pdf.set_font(self.body_family, "", 10)
        pdf.set_text_color(*_TEXT)
        pdf.set_draw_color(*_BORDER)
        pdf.set_fill_color(255, 255, 255)  # cells would keep a code block's shading
        from fpdf.enums import TableCellFillMode
        from fpdf.fonts import FontFace

        aligns = tuple(a.upper() for a in el.align)
        options: dict = {"text_align": aligns, "line_height": 6, "markdown": True}
        if el.widths:
            options["col_widths"] = tuple(el.widths)
        if el.striped:
            # EVEN_ROWS counts the header as row 0: it shades the header and
            # every second body row, like the HTML output.
            options["cell_fill_color"] = _STRIPE
            options["cell_fill_mode"] = TableCellFillMode.EVEN_ROWS

        if el.header_groups:
            options["num_heading_rows"] = 2
            if el.striped:
                options["cell_fill_mode"] = TableCellFillMode.ROWS

        def face(style: CellStyle, footer: bool = False) -> Optional[FontFace]:
            if not (style or footer):
                return None
            fill = to_rgb(style.background, True) if style.background else None
            if footer and fill is None and el.striped:
                fill = (255, 255, 255)  # the footer is never striped
            return FontFace(
                emphasis="BOLD" if style.bold or footer else None,
                color=to_rgb(style.color) if style.color else None,
                fill_color=fill,
            )

        with pdf.table(**options) as table:
            if el.header_groups:
                groups = table.row()
                for _, parts, colspan in el.header_groups:
                    groups.cell(self._t(self._cell_text(pdf, parts, heading=True)), colspan=colspan,
                                align="CENTER", style=FontFace(fill_color=_STRIPE) if el.striped else None)
            header = table.row()
            for parts in el.headers:
                header.cell(self._t(self._cell_text(pdf, parts, heading=True)))
            for i in range(len(el.rows)):
                row = table.row()
                for j, parts, rowspan, colspan in el.row_cells(i):
                    row.cell(self._t(self._cell_text(pdf, parts)), style=face(el.style_at(i, j)),
                             align=el.align[j].upper(), rowspan=rowspan, colspan=colspan)
            if el.footer is not None:
                row = table.row()
                for j, parts, colspan in el.footer_cells():
                    style = el.footer_styles.get(j, CellStyle())
                    # Bold comes from the cell style, so bold markers would toggle it off.
                    row.cell(self._t(self._cell_text(pdf, parts, heading=True)), style=face(style, footer=True),
                             align=el.align[j].upper(), colspan=colspan)
        if el.caption:
            self._caption(pdf, el)
        pdf.ln(2.5)

    def _image(self, pdf, el: Image) -> None:
        try:
            if os.path.isfile(el.src):
                source, width = self._picture(Figure(el.src), pdf.epw, pdf.eph)
                pdf.image(source, w=width)
            else:
                pdf.image(el.src, w=pdf.epw)
        except Exception:
            # Missing/remote/unreadable file: render a placeholder, keep going.
            pdf.set_font(self.body_family, "I", 10)
            pdf.set_text_color(*_MUTED)
            pdf.multi_cell(0, 6, self._t(f"[{self._labels['image']}: {el.alt or el.src}]"),
                           new_x="LMARGIN", new_y="NEXT")
        else:
            if el.title:
                pdf.set_font(self.body_family, "I", 9)
                pdf.set_text_color(*_MUTED)
                pdf.multi_cell(0, 5, self._t(el.title), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    # -- inline ----------------------------------------------------------

    def _write_parts(
        self,
        pdf,
        parts: Iterable[InlineContent],
        size: float,
        base_style: str = "",
        color: tuple = _TEXT,
        link: Union[int, str] = "",
        vpos: str = "LINE",
    ) -> None:
        """Write inline content; nested spans add to the style, colour, link
        and vertical position (``vpos``) of the spans around them."""
        h = size * 0.55

        def nested(span: Inline, style: str = "", **changes) -> None:
            options = {"color": color, "link": link, "vpos": vpos, **changes}
            self._write_parts(pdf, span.content, size, self._merge(base_style, style), **options)

        for part in parts:
            # Set again for each part, since a nested one changes them.
            pdf.set_text_color(*color)
            pdf.char_vpos = vpos
            if not isinstance(part, Inline):
                pdf.set_font(self.body_family, base_style, size)
                pdf.write(h, self._t(str(part)), link=link)
            elif part.style in ("bold", "italic", "strike"):
                nested(part, {"bold": "B", "italic": "I", "strike": "S"}[part.style])
            elif part.style == "link":
                nested(part, "U", color=self._accent, link=part.href)
            elif part.style in ("sub", "sup"):
                nested(part, vpos=part.style.upper())
            elif part.style == "code":
                pdf.set_font(self.mono_family, base_style, size * 0.92)
                pdf.write(h, self._t(part.text), link=link)
            elif part.style == "math":
                pdf.write(h, self._math_text(pdf, part.text, size, base_style), link=link)
            elif part.style == "ref":
                shown = self._numbering.ref_text(part.href, part.text)
                pdf.set_font(self.body_family, base_style, size)
                pdf.set_text_color(*self._accent)
                pdf.write(h, self._t(shown), link=self._ref_link(pdf, part.href))
            elif part.style == "footnote":
                n, target = self._add_footnote(pdf, part.text)
                pdf.set_font(self.body_family, base_style, size)
                pdf.set_text_color(*self._accent)
                pdf.char_vpos = "SUP"
                pdf.write(h, str(n), link=target)
            else:
                pdf.set_font(self.body_family, base_style, size)
                pdf.write(h, self._t(part.text), link=link)
        pdf.set_text_color(*color)
        pdf.char_vpos = "LINE"

    @staticmethod
    def _merge(base: str, extra: str) -> str:
        return "".join(s for s in ("B", "I", "U", "S") if s in base or s in extra)

    @staticmethod
    def _plain(parts: list[InlineContent]) -> str:
        return plain_text(parts)

    def _cell_text(self, pdf, parts: Iterable[InlineContent], heading: bool = False) -> str:
        """Table cell content in fpdf2's markdown, which tables render with
        mixed styles: bold, italic, strikethrough and links. All text is
        escaped, so user text is never read as markup. Code spans and
        cross-references become plain text (cells can't switch fonts or hold
        internal links); footnotes and digit sub/superscripts use Unicode
        superscript/subscript characters when the font has them."""
        out = []
        for p in parts:
            if not isinstance(p, Inline):
                out.append(self._md_escape(str(p)))
            elif heading and p.style == "bold":
                # Header cells are already bold; a marker would toggle it off.
                out.append(self._cell_text(pdf, p.content, heading))
            elif p.style in _CELL_MARKERS:
                marker = _CELL_MARKERS[p.style]
                inner = self._cell_text(pdf, p.content, heading)
                out.append(f"{marker}{inner}{marker}" if inner else "")
            elif p.style == "link":
                out.append(self._cell_link(pdf, p, heading))
            elif p.style == "footnote":
                n, _ = self._add_footnote(pdf, p.text)
                marker = str(n).translate(_SUPERSCRIPT)
                out.append(marker if self._has_glyphs(pdf, marker) else f"[{n}]")
            elif p.children:
                out.append(self._cell_text(pdf, p.children, heading))
            elif p.style in ("sub", "sup") and p.text.isdigit():
                # Digits have Unicode sub/superscript forms (CO₂, m²), but
                # not every font has them (Arial lacks subscripts).
                mapped = p.text.translate(_SUPERSCRIPT if p.style == "sup" else _SUBSCRIPT)
                out.append(mapped if self._has_glyphs(pdf, mapped) else p.text)
            elif p.style == "ref":
                out.append(self._md_escape(self._numbering.ref_text(p.href, p.text)))
            elif p.style == "math":
                out.append(self._md_escape(self._math_text(pdf, p.text)))
            else:
                out.append(self._md_escape(p.text))
        return "".join(out)

    def _cell_link(self, pdf, span: Inline, heading: bool) -> str:
        """A link in a table cell. fpdf2 takes link text literally, so a style
        around the whole text goes outside the link and others are dropped."""
        before = after = ""
        content = span.content
        while len(content) == 1 and isinstance(content[0], Inline) and content[0].style in _CELL_MARKERS:
            style = content[0].style
            if not (heading and style == "bold"):
                before, after = before + _CELL_MARKERS[style], _CELL_MARKERS[style] + after
            content = content[0].content
        text = plain_text(content)
        if _LINKABLE.fullmatch(text) and "(" not in span.href and ")" not in span.href:
            return f"{before}[{text}]({span.href}){after}"  # not escaped: read literally
        return self._cell_text(pdf, span.content, heading)

    def _has_glyphs(self, pdf, text: str) -> bool:
        if not self.unicode:
            return False
        cmap = getattr(pdf.current_font, "cmap", None)
        return cmap is not None and all(ord(ch) in cmap for ch in text)

    # -- footnotes -------------------------------------------------------

    def _add_footnote(self, pdf, text: str) -> tuple[int, int]:
        # PDF has no automatic page-bottom footnotes, so notes are collected
        # here and rendered as linked endnotes after the content.
        link = pdf.add_link()
        self._footnotes.append((text, link))
        return len(self._footnotes), link

    def _endnotes(self, pdf) -> None:
        self._keep_with_next(pdf)
        notes = self._labels["notes"]
        pdf.start_section(self._t(notes), level=0)
        self._heading(pdf, [notes], 2)
        for n, (text, link) in enumerate(self._footnotes, start=1):
            pdf.set_link(link, y=pdf.get_y(), page=pdf.page_no())
            pdf.set_font(self.body_family, "", 10)
            pdf.set_text_color(*_TEXT)
            pdf.multi_cell(0, 5.5, self._t(f"{n}. {text}"), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
