"""The Report — top-level container plus export entry points."""

from __future__ import annotations

import datetime as _dt
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence, Union

from .cover import Cover, make_cover
from .elements import Container
from .labels import check_labels
from .page import Page, make_page, parse_band
from .theme import Theme, make_theme


class Report(Container):
    """A report document.

    Content is added through the fluent builder methods inherited from
    :class:`~reportsmith.elements.Container` (``paragraph``, ``table``,
    ``section``, ...) and exported with :meth:`to_markdown` /
    :meth:`to_html` / :meth:`to_latex` / :meth:`to_pdf`, or saved with the
    matching ``save_*`` methods or :meth:`save` (and :meth:`to_docx` /
    :meth:`save_docx` for Word).

    ``description``, ``keywords`` and ``language`` are document metadata:
    HTML ``<meta>`` tags and ``lang``, PDF document properties, LaTeX's PDF
    fields, and optional Markdown front matter.

    ``language`` also sets the built-in labels ("Figure", "Contents",
    "Note", ...): Czech, Dutch, English, French, German, Italian, Polish,
    Portuguese, Spanish and Swedish are included, and other languages use
    English. ``labels`` overrides single labels, e.g. ``{"figure": "Fig."}``;
    see :mod:`reportsmith.labels` for the keys.

    ``header`` and ``footer`` are running page headers/footers for PDF,
    LaTeX and printed HTML: a string (centred) or a ``(left, centre,
    right)`` tuple, with ``{page}``, ``{pages}``, ``{title}``,
    ``{subtitle}``, ``{author}`` and ``{date}`` placeholders. The header is
    left off the first page. The default footer is the page number;
    ``None`` removes it.

    ``cover`` adds a cover page: ``True`` for one with the title, subtitle,
    author and date, or a :class:`~reportsmith.Cover` to add a logo, an
    organization name and a note. It replaces the title block and fills the
    first page, which then has neither header nor footer.

    ``section_numbers`` numbers sections and headings ("1", "1.1", ...) in
    every format: ``True`` numbers three levels deep, an int 1-5 sets the
    depth, ``False`` (default) turns numbering off.

    ``page`` sets the paper size, orientation and margins: a
    :class:`~reportsmith.Page`, or just a size name such as ``"letter"``.

    ``theme`` is a :class:`~reportsmith.Theme` with the accent colour,
    heading colour and fonts to use in every format. (HTML's light / dark
    setting is separate: ``to_html(theme="dark")``.)
    """

    def __init__(
        self,
        title: str,
        author: str = "",
        date: Optional[Union[str, _dt.date, _dt.datetime]] = None,
        subtitle: str = "",
        description: str = "",
        keywords: Sequence[str] = (),
        language: str = "en",
        header: Union[None, str, Sequence[str]] = None,
        footer: Union[None, str, Sequence[str]] = "{page}",
        section_numbers: Union[bool, int] = False,
        cover: Union[None, bool, Cover] = False,
        labels: Optional[Mapping[str, str]] = None,
        page: Union[None, str, Page] = None,
        theme: Optional[Theme] = None,
    ):
        super().__init__()
        self.title = title
        self.author = author
        self.subtitle = subtitle
        self.description = description
        if isinstance(keywords, str):
            raise TypeError("keywords must be a sequence of strings, not a single string")
        self.keywords = [str(k) for k in keywords]
        self.language = language
        self.labels = check_labels(labels)
        self.header = parse_band(header, "header")
        self.footer = parse_band(footer, "footer")
        if isinstance(section_numbers, bool):
            section_numbers = 3 if section_numbers else 0
        if not 0 <= section_numbers <= 5:
            raise ValueError(f"section_numbers must be a bool or a depth 0-5, got {section_numbers}")
        self.section_numbers = section_numbers
        self.cover = cover  # normalized by the setters
        self.page = page
        self.theme = theme
        if date is None:
            self.date = _dt.date.today().isoformat()
        elif isinstance(date, (_dt.date, _dt.datetime)):
            self.date = date.isoformat()
        else:
            self.date = str(date)
        self._level = 1  # report title is <h1>, top-level sections are <h2>

    @property
    def cover(self) -> Optional[Cover]:
        """The report's :class:`~reportsmith.Cover`, or ``None``. May be
        set to ``True``, ``False``/``None`` or a ``Cover``."""
        return self._cover

    @cover.setter
    def cover(self, value: Union[None, bool, Cover]) -> None:
        self._cover = make_cover(value)

    @property
    def page(self) -> Page:
        """The report's :class:`~reportsmith.Page`. May be set to a ``Page``,
        a size name, or ``None`` for the default."""
        return self._page

    @page.setter
    def page(self, value: Union[None, str, Page]) -> None:
        self._page = make_page(value)

    @property
    def theme(self) -> Theme:
        """The report's :class:`~reportsmith.Theme`; ``None`` resets it."""
        return self._theme

    @theme.setter
    def theme(self, value: Optional[Theme]) -> None:
        self._theme = make_theme(value)

    # -- export ----------------------------------------------------------

    def to_markdown(
        self, assets_dir: Optional[Union[str, Path]] = None, front_matter: bool = False
    ) -> str:
        """Render the report as a Markdown string.

        Figures made from plots or image bytes are embedded as data URIs,
        or written as files into ``assets_dir`` when given.
        ``front_matter=True`` starts the document with a YAML metadata block
        (title, author, date, ...) for static-site generators.
        """
        from .renderers.markdown import MarkdownRenderer

        return MarkdownRenderer(assets_dir=assets_dir, front_matter=front_matter).render(self)

    def to_html(
        self,
        full_document: bool = True,
        css: Optional[str] = None,
        theme: str = "auto",
        highlight: bool = False,
        mathjax: Union[bool, str, Path] = True,
    ) -> str:
        """Render the report as HTML.

        ``full_document=True`` (default) produces a standalone page with
        embedded CSS; ``False`` produces only the body fragment. Pass ``css``
        to replace the built-in stylesheet, or ``theme`` (``"auto"``,
        ``"light"`` or ``"dark"``) to choose its colours. ``highlight=True``
        colours code blocks with Pygments (``pip install
        reportsmith[highlight]``). A full document with math loads MathJax
        from a CDN to typeset it: ``mathjax`` may be a URL of another
        MathJax build (e.g. self-hosted), or ``False`` to leave it out. For
        a page that shows math offline, ``mathjax="embed"`` embeds MathJax's
        SVG build in the page (downloaded once, then cached; about 2 MB), and
        a ``Path`` embeds a local copy of a MathJax build.
        """
        from .renderers.html import HtmlRenderer

        return HtmlRenderer(
            full_document=full_document, css=css, theme=theme, highlight=highlight, mathjax=mathjax
        ).render(self)

    def to_pdf(
        self,
        fonts: Optional[Sequence[str]] = None,
        mono_fonts: Optional[Sequence[str]] = None,
        highlight: bool = False,
    ) -> bytes:
        """Render the report as PDF bytes.

        Requires the optional ``fpdf2`` dependency (``pip install
        reportsmith[pdf]``). ``fonts`` / ``mono_fonts`` are optional
        (regular, bold, italic, bold-italic) TTF path quadruples; by default
        a Unicode-capable system font family is auto-detected.
        ``highlight=True`` colours code blocks with Pygments.
        """
        from .renderers.pdf import PdfRenderer

        return PdfRenderer(fonts=fonts, mono_fonts=mono_fonts, highlight=highlight).render(self)

    def to_latex(
        self,
        full_document: bool = True,
        document_class: str = "article",
        class_options: str = "11pt,a4paper",
        preamble: str = "",
        numbered: bool = False,
        assets_dir: Optional[Union[str, Path]] = None,
        highlight: bool = False,
    ) -> str:
        """Render the report as LaTeX source.

        ``full_document=True`` (default) produces a compilable document with
        a title block; ``False`` produces only the body content. ``preamble``
        is appended to the built-in preamble; ``numbered=True`` numbers
        sections. Figures made from plots or image bytes are written as files
        into ``assets_dir``, which is required when the report has any.
        ``highlight=True`` colours code blocks with Pygments.
        """
        from .renderers.latex import LatexRenderer

        return LatexRenderer(
            full_document=full_document,
            document_class=document_class,
            class_options=class_options,
            preamble=preamble,
            numbered=numbered,
            assets_dir=assets_dir,
            highlight=highlight,
        ).render(self)

    def to_docx(self, highlight: bool = False) -> bytes:
        """Render the report as a Word document (``.docx`` bytes).

        Needs no extra packages. ``highlight=True`` colours code blocks with
        Pygments. A report with a table of contents asks Word to update
        fields when the file is opened, which fills in its page numbers.
        """
        from .renderers.docx import DocxRenderer

        return DocxRenderer(highlight=highlight).render(self)

    def save_docx(self, path: Union[str, Path], highlight: bool = False) -> Path:
        """Write the Word export to ``path`` and return it."""
        path = Path(path)
        path.write_bytes(self.to_docx(highlight=highlight))
        return path

    def save_markdown(self, path: Union[str, Path], front_matter: bool = False) -> Path:
        """Write the Markdown export to ``path`` and return it.

        Figures made from plots or image bytes are written into a
        ``<name>_files`` folder next to it.
        """
        from .renderers.markdown import MarkdownRenderer

        path = Path(path)
        assets_dir, assets_url = _assets_for(path)
        text = MarkdownRenderer(
            assets_dir=assets_dir, assets_url=assets_url, front_matter=front_matter
        ).render(self)
        path.write_text(text, encoding="utf-8")
        return path

    def save_html(
        self,
        path: Union[str, Path],
        full_document: bool = True,
        css: Optional[str] = None,
        theme: str = "auto",
        highlight: bool = False,
        mathjax: Union[bool, str, Path] = True,
    ) -> Path:
        """Write the HTML export to ``path`` and return it."""
        path = Path(path)
        html = self.to_html(
            full_document=full_document, css=css, theme=theme, highlight=highlight, mathjax=mathjax
        )
        path.write_text(html, encoding="utf-8")
        return path

    def save_latex(
        self,
        path: Union[str, Path],
        full_document: bool = True,
        document_class: str = "article",
        class_options: str = "11pt,a4paper",
        preamble: str = "",
        numbered: bool = False,
        highlight: bool = False,
    ) -> Path:
        """Write the LaTeX export to ``path`` and return it.

        Figures made from plots or image bytes are written into a
        ``<name>_files`` folder next to it (plots as vector PDF).
        """
        from .renderers.latex import LatexRenderer

        path = Path(path)
        assets_dir, assets_url = _assets_for(path)
        text = LatexRenderer(
            full_document=full_document,
            document_class=document_class,
            class_options=class_options,
            preamble=preamble,
            numbered=numbered,
            assets_dir=assets_dir,
            assets_url=assets_url,
            highlight=highlight,
        ).render(self)
        path.write_text(text, encoding="utf-8")
        return path

    def save_pdf(
        self,
        path: Union[str, Path],
        fonts: Optional[Sequence[str]] = None,
        mono_fonts: Optional[Sequence[str]] = None,
        highlight: bool = False,
    ) -> Path:
        """Write the PDF export to ``path`` and return it (requires fpdf2)."""
        path = Path(path)
        path.write_bytes(self.to_pdf(fonts=fonts, mono_fonts=mono_fonts, highlight=highlight))
        return path

    def save(self, path: Union[str, Path], **options: Any) -> Path:
        """Write the report in the format given by the file extension.

        ``.md`` / ``.markdown``, ``.html`` / ``.htm``, ``.tex``, ``.pdf`` and
        ``.docx`` call :meth:`save_markdown`, :meth:`save_html`,
        :meth:`save_latex`, :meth:`save_pdf` and :meth:`save_docx`;
        ``options`` are passed on to that method.
        """
        path = Path(path)
        method = _SAVERS.get(path.suffix.lower())
        if method is None:
            known = ", ".join(sorted(_SAVERS))
            raise ValueError(
                f"Can't tell the format of {path.name!r} from its extension; use one of {known}"
            )
        return getattr(self, method)(path, **options)


_SAVERS = {
    ".md": "save_markdown",
    ".markdown": "save_markdown",
    ".html": "save_html",
    ".htm": "save_html",
    ".tex": "save_latex",
    ".pdf": "save_pdf",
    ".docx": "save_docx",
}


def _assets_for(path: Path) -> tuple[Path, str]:
    """Folder for a saved document's figure files, and how the document
    refers to it (relative, so the output can be moved as a whole)."""
    folder = f"{path.stem}_files"
    return path.parent / folder, f"{folder}/"
