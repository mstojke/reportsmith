"""HTML renderer — produces a standalone styled document or a body fragment."""

from __future__ import annotations

from html import escape
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Optional, Union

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
from ..assets import data_uri, path_reference
from ..colors import BACKGROUND_COLORS, DARK_BACKGROUND_COLORS, DARK_TEXT_COLORS, TEXT_COLORS, for_dark, to_hex
from ..highlight import html_css as highlight_css, html_spans, require_pygments
from ..inline import Inline, InlineContent, has_span, map_spans
from ..labels import callout_title, caption_list_title, labels_for, toc_title
from ..numbering import HTML_PREFIXES, Numbering, iter_elements, listed_kinds, turns_landscape
from ..page import segments
from ..theme import Theme
from ..toc import TocEntry, build_tree, collect_entries, find_tocs, heading_anchors

if TYPE_CHECKING:
    from ..report import Report

_LIGHT_VARS = """\
  --text: #1f2933;
  --muted: #6b7280;
  --border: #d7dbe0;
  --accent: #1d4ed8;
  --code-bg: #f3f4f6;
  --bg: #ffffff;
  --note: #1d4ed8;
  --tip: #15803d;
  --important: #7c3aed;
  --warning: #b45309;
  --caution: #b91c1c;
  --stripe: #f8f9fb;
""" + "".join(f"  --cell-{n}: {TEXT_COLORS[n]};\n  --cell-bg-{n}: {BACKGROUND_COLORS[n]};\n" for n in TEXT_COLORS)
_DARK_VARS = """\
  --text: #e5e7eb;
  --muted: #9ca3af;
  --border: #374151;
  --accent: #60a5fa;
  --code-bg: #1f2937;
  --bg: #111827;
  --note: #60a5fa;
  --tip: #4ade80;
  --important: #a78bfa;
  --warning: #fbbf24;
  --caution: #f87171;
  --stripe: #182231;
""" + "".join(f"  --cell-{n}: {DARK_TEXT_COLORS[n]};\n  --cell-bg-{n}: {DARK_BACKGROUND_COLORS[n]};\n" for n in TEXT_COLORS)
_BASE_CSS = """\
body {
  margin: 0 auto;
  max-width: 52rem;
  padding: 2rem 1.5rem 4rem;
  font-family: -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  line-height: 1.6;
  color: var(--text);
  background: var(--bg);
}
h1, h2, h3, h4, h5, h6 { line-height: 1.25; margin: 1.6em 0 0.5em; }
h1 { font-size: 1.9rem; margin-top: 0; }
h2 { font-size: 1.4rem; border-bottom: 1px solid var(--border); padding-bottom: 0.25em; }
h3 { font-size: 1.15rem; }
a { color: var(--accent); }
.report-meta { color: var(--muted); font-size: 0.9rem; margin-bottom: 2rem; }
.report-meta .subtitle { font-size: 1.05rem; font-style: italic; }
table { border-collapse: collapse; margin: 1em 0; width: 100%; }
th, td { border: 1px solid var(--border); padding: 0.45em 0.7em; text-align: left; }
th { background: var(--code-bg); }
caption { caption-side: bottom; color: var(--muted); font-size: 0.85rem; padding-top: 0.4em; }
code { background: var(--code-bg); border-radius: 4px; padding: 0.15em 0.35em; font-size: 0.9em; }
pre { background: var(--code-bg); border-radius: 8px; padding: 1em; overflow-x: auto; }
pre code { background: none; padding: 0; }
blockquote { border-left: 4px solid var(--border); color: var(--muted); margin: 1em 0; padding: 0.1em 1em; }
img { max-width: 100%; }
hr { border: none; border-top: 1px solid var(--border); margin: 2em 0; }
nav.toc { border: 1px solid var(--border); border-radius: 8px; padding: 0.8em 1.2em; margin: 1.5em 0; }
nav.toc .toc-title { font-weight: 600; margin-bottom: 0.3em; }
nav.toc ul { list-style: none; margin: 0; padding-left: 1.2em; }
nav.toc > ul { padding-left: 0; }
nav.toc a { text-decoration: none; }
nav.toc a:hover { text-decoration: underline; }
dt { font-weight: 600; }
dd { margin: 0 0 0.6em 1.5em; }
ul.task-list { list-style: none; padding-left: 0.2em; }
ul.task-list input { margin: 0 0.5em 0 0; }
.callout { --callout: var(--accent); border-left: 4px solid var(--callout); border-radius: 6px; background: var(--code-bg); padding: 0.6em 1em; margin: 1em 0; }
.callout > :last-child { margin-bottom: 0; }
.callout-title { color: var(--callout); font-weight: 600; margin: 0 0 0.3em; }
.callout-note { --callout: var(--note); }
.callout-tip { --callout: var(--tip); }
.callout-important { --callout: var(--important); }
.callout-warning { --callout: var(--warning); }
.callout-caution { --callout: var(--caution); }
sup.footnote-ref a { text-decoration: none; }
.footnotes { color: var(--muted); font-size: 0.9rem; margin-top: 3em; }
.footnote-back { text-decoration: none; }
figure { margin: 1.5em 0; text-align: center; }
figure img { max-width: 100%; }
figcaption, caption { color: var(--muted); font-size: 0.85rem; }
figcaption { margin-top: 0.4em; }
.caption-label { font-weight: 600; }
table.striped tbody tr:nth-child(even) { background: var(--stripe); }
tfoot td { font-weight: 600; border-top: 2px solid var(--muted); }
td.cell-bold { font-weight: 600; }
.equation { margin: 1em 0; padding: 0.25em 0; overflow-x: auto; overflow-y: hidden; text-align: center; }
.cover { display: flex; flex-direction: column; align-items: center; text-align: center; min-height: 70vh; margin-bottom: 3rem; padding-bottom: 2rem; border-bottom: 1px solid var(--border); }
.cover-top { display: flex; flex-direction: column; align-items: center; gap: 1rem; width: 100%; }
.cover-logo { max-height: 30vh; object-fit: contain; }
.cover-org { color: var(--muted); font-size: 1.1rem; font-weight: 600; letter-spacing: 0.04em; }
.cover-main { flex: 1; display: flex; flex-direction: column; justify-content: center; padding: 3rem 0; }
.cover h1 { font-size: 2.6rem; margin: 0; }
.cover-subtitle { color: var(--muted); font-size: 1.3rem; margin-top: 0.6rem; }
.cover-rule { width: 4rem; border-top: 3px solid var(--accent); margin: 1.6rem auto; }
.cover-meta { font-size: 1.05rem; }
.cover-note { color: var(--muted); font-size: 0.85rem; }
""" + "".join(
    f".cell-{n} {{ color: var(--cell-{n}); }}\n.cell-bg-{n} {{ background: var(--cell-bg-{n}); }}\n"
    for n in TEXT_COLORS
)
# Printing always uses the light colours, keeps blocks whole where it can,
# and shows the target of external links.
_PRINT_CSS = (
    "@media print {\n"
    "  :root {\n" + _LIGHT_VARS.replace("\n  ", "\n    ").replace("  --text", "    --text", 1) + "  }\n"
    """\
  body { max-width: none; padding: 0; }
  h1, h2, h3, h4, h5, h6 { break-after: avoid; }
  figure, pre, blockquote, .callout, tr, img { break-inside: avoid; }
  pre { white-space: pre-wrap; overflow: visible; }
  a[href^="http"]::after { content: " (" attr(href) ")"; color: var(--muted); font-size: 0.85em; word-break: break-all; }
  .page-break { break-after: page; }
  /* The cover fills the first page (vh is the page area when printing). */
  .cover { height: 100vh; min-height: 0; box-sizing: border-box; margin: 0; padding: 0; border: none; break-after: page; overflow: hidden; }
}
"""
)

THEMES = ("auto", "light", "dark")

_FONT_STACK = '-apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'


def brand_css(brand: Theme, theme: str = "auto") -> str:
    """Rules that apply a report's :class:`~reportsmith.Theme` on top of the
    default stylesheet in the given colour theme."""

    def variables(dark: bool) -> str:
        out = ""
        for name, value in (("accent", brand.accent), ("heading", brand.heading_color)):
            if value is not None:
                out += f" --{name}: {for_dark(value) if dark else to_hex(value)};"
        return out

    css = ""
    if variables(False):
        css += f":root {{{variables(theme == 'dark')} }}\n"
        if theme == "auto":
            css += f"@media (prefers-color-scheme: dark) {{ :root {{{variables(True)} }} }}\n"
        if theme != "light":  # printing always uses the light colours
            css += f"@media print {{ :root {{{variables(False)} }} }}\n"
    if brand.heading_color is not None:
        css += "h1, h2, h3, h4, h5, h6 { color: var(--heading); }\n"
    if brand.font is not None:
        css += f"body {{ font-family: {_css_string(brand.font)}, {_FONT_STACK}; }}\n"
    if brand.mono_font is not None:
        css += f"code, pre {{ font-family: {_css_string(brand.mono_font)}, monospace; }}\n"
    return css


def theme_css(theme: str = "auto", brand: Optional[Theme] = None) -> str:
    """The default stylesheet for a colour theme.

    ``"auto"`` follows the reader's light/dark preference
    (``prefers-color-scheme``); ``"light"`` and ``"dark"`` are fixed.
    ``brand`` adds a report's :class:`~reportsmith.Theme`.
    """
    if theme not in THEMES:
        raise ValueError(f"theme must be one of {', '.join(map(repr, THEMES))}, got {theme!r}")
    if theme == "auto":
        dark = _DARK_VARS.replace("  --", "    --")
        root = (
            ":root {\n" + _LIGHT_VARS + "}\n"
            "@media (prefers-color-scheme: dark) {\n  :root {\n" + dark + "  }\n}\n"
        )
    else:
        root = ":root {\n" + (_LIGHT_VARS if theme == "light" else _DARK_VARS) + "}\n"
    return root + _BASE_CSS + _PRINT_CSS + (brand_css(brand, theme) if brand is not None else "")


def _css_string(text: str) -> str:
    # "<" is escaped too, so a header can't close the <style> element.
    escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\A ").replace("<", "\\3C ")
    return f'"{escaped}"'


def page_css(report: "Report") -> str:
    """``@page`` rules: the paper size and margins, when the report sets
    them, and its running header and footer.

    Margin boxes print in Chromium-based browsers and paged-media tools
    (WeasyPrint, Paged.js, Prince); other browsers ignore them.
    """
    page = report.page
    family = f"{_css_string(report.theme.font)}, " if report.theme.font else ""
    box_style = f"font: 9pt {family}{_FONT_STACK}; color: #6b7280;"
    boxes = []
    for band, edge in ((report.header, "top"), (report.footer, "bottom")):
        if band is None:
            continue
        for text, position in zip(band, ("left", "center", "right")):
            if not text:
                continue
            content = " ".join(
                {"page": "counter(page)", "pages": "counter(pages)"}.get(kind) or _css_string(value)
                for kind, value in segments(text, report)
            )
            boxes.append(f"  @{edge}-{position} {{ content: {content}; {box_style} }}\n")
    margins = page.box(20, 18)
    landscape = turns_landscape(report)
    size = "" if page.is_default_size and not landscape else f"  size: {page.width:g}mm {page.height:g}mm;\n"
    if not (boxes or size or page.margins is not None):
        return ""
    edge_css = "20mm 18mm" if page.margins is None else " ".join(f"{m:g}mm" for m in margins)
    css = f"@page {{\n{size}  margin: {edge_css};\n" + "".join(boxes) + "}\n"
    if size:
        # A picture as wide as a landscape page can be taller than it.
        room = page.height - margins[0] - margins[2]
        css += f"@media print {{ img {{ max-height: {room * 0.85:.0f}mm; object-fit: contain; }} }}\n"
    if landscape:
        turned = page.turned
        room = turned.height - margins[0] - margins[2]
        css += (
            f"@page rs-landscape {{\n  size: {turned.width:g}mm {turned.height:g}mm;\n}}\n"
            "@media print {\n"
            "  .rs-landscape { page: rs-landscape; break-before: page; break-after: page; }\n"
            f"  .rs-landscape img {{ max-height: {room * 0.85:.0f}mm; }}\n"
            "}\n"
        )
    # The first page has the title block instead of a header; a cover
    # page has neither header nor footer.
    edges = ("top", "bottom") if report.cover is not None else ("top",) if report.header is not None else ()
    if edges:
        css += "@page :first {\n" + "".join(
            f"  @{edge}-{position} {{ content: none; }}\n"
            for edge in edges
            for position in ("left", "center", "right")
        ) + "}\n"
    return css


#: MathJax build loaded by HTML documents that contain math.
MATHJAX_URL = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-chtml.js"


#: MathJax's SVG build, embedded by ``to_html(mathjax="embed")``: it draws
#: math as SVG paths, so it needs no web fonts and works offline.
MATHJAX_SVG_URL = "https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js"

_MATHJAX_CONFIG = (
    "window.MathJax = {tex: {inlineMath: [['\\\\(', '\\\\)']], "
    "displayMath: [['\\\\[', '\\\\]']]}};"
)


def mathjax_tags(url: str = MATHJAX_URL) -> str:
    """``<script>`` tags that typeset the report's math with MathJax.

    Only ``\\(...\\)`` and ``\\[...\\]`` are read as math (not ``$``), so
    dollar signs in ordinary text are left alone.
    """
    return f"<script>{_MATHJAX_CONFIG}</script>\n<script defer src=\"{escape(url, quote=True)}\"></script>\n"


def mathjax_inline_tags(source: str) -> str:
    """``<script>`` tags with a MathJax build's code embedded in the page,
    so its math displays without a network connection."""
    # "</script" would end the element early; "<\/" means the same in JavaScript.
    code = source.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")
    return f"<script>{_MATHJAX_CONFIG}</script>\n<script>{code}</script>\n"


def cache_dir() -> Path:
    """Where reportsmith caches downloads: ``$REPORTSMITH_CACHE``, else the
    platform's cache folder (``%LOCALAPPDATA%``, ``~/Library/Caches``,
    ``$XDG_CACHE_HOME`` or ``~/.cache``) + ``reportsmith``."""
    if os.environ.get("REPORTSMITH_CACHE"):
        return Path(os.environ["REPORTSMITH_CACHE"])
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "reportsmith"


def fetch_mathjax(url: str = MATHJAX_SVG_URL) -> str:
    """MathJax's code from ``url``, downloaded once and then read from the
    cache (:func:`cache_dir`)."""
    path = cache_dir() / ("mathjax-" + url.rstrip("/").split("/npm/")[-1].replace("/", "-").replace("@", "-"))
    if path.is_file():
        return path.read_text(encoding="utf-8")
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 (fixed https URL)
            source = response.read().decode("utf-8")
    except OSError as exc:
        raise RuntimeError(
            f"Couldn't download MathJax from {url} ({exc}). Pass a local copy instead: "
            "to_html(mathjax=Path('tex-svg.js'))"
        ) from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    return source


def has_math(report: "Report") -> bool:
    """Whether the report contains any equation or inline math."""
    for el in iter_elements(report):
        if isinstance(el, Equation):
            return True
        for parts in _inline_lists(el):
            if has_span(parts, "math"):
                return True
    return False


def _inline_lists(el: Element) -> list[list[InlineContent]]:
    """The inline-content lists inside one element (not its children)."""
    if isinstance(el, (Paragraph, Quote, Heading)):
        return [el.parts]
    if isinstance(el, Section):
        return [el.title_parts]
    if isinstance(el, ListElement):
        out: list[list[InlineContent]] = []
        for item in el.items:
            out.extend(_inline_lists(item) if isinstance(item, ListElement) else [item])
        return out
    if isinstance(el, Table):
        rows = [[parts for _, parts, _ in el.header_groups], el.headers, *el.rows] + ([el.footer] if el.footer is not None else [])
        return [cell for row in rows for cell in row]
    if isinstance(el, DefinitionList):
        return [part for pair in el.items for part in pair]
    if isinstance(el, TaskList):
        return [text for _, text in el.items]
    return []


#: The default stylesheet (automatic light/dark theme).
DEFAULT_CSS = theme_css("auto")


class HtmlRenderer:
    """Renders a Report to HTML.

    With ``full_document=True`` output is a complete standalone page with the
    stylesheet embedded; otherwise only the body markup is produced.
    """

    def __init__(
        self,
        full_document: bool = True,
        css: Optional[str] = None,
        theme: str = "auto",
        highlight: bool = False,
        mathjax: Union[bool, str, Path] = True,
    ):
        if isinstance(mathjax, str) and not mathjax.strip():
            raise ValueError("mathjax must be True, False, a URL, 'embed' or a Path")
        self.full_document = full_document
        self.mathjax = mathjax
        self.css = theme_css(theme) if css is None else css
        # The report's theme styles the built-in stylesheet, not a custom one.
        self._brand_theme = theme if css is None else None
        self.highlight = highlight
        if highlight:
            require_pygments()
            # Token colours are added even to a custom stylesheet.
            self.css += highlight_css("auto" if css is not None else theme)

    def render(self, report: "Report") -> str:
        body = self._body(report)
        if not self.full_document:
            return body
        from .. import __version__

        meta = [
            ("author", report.author),
            ("description", report.description),
            ("keywords", ", ".join(report.keywords)),
            ("generator", f"reportsmith {__version__}"),
        ]
        meta_tags = "".join(
            f'<meta name="{name}" content="{escape(value, quote=True)}">\n'
            for name, value in meta
            if value
        )
        brand = brand_css(report.theme, self._brand_theme) if self._brand_theme is not None else ""
        return (
            "<!DOCTYPE html>\n"
            f'<html lang="{escape(report.language, quote=True)}">\n<head>\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"{meta_tags}"
            f"<title>{escape(report.title)}</title>\n"
            f"<style>\n{self.css}{brand}{page_css(report)}</style>\n"
            f"{self._math_scripts(report)}"
            "</head>\n<body>\n"
            f"{body}"
            "</body>\n</html>\n"
        )

    def _body(self, report: "Report") -> str:
        self._report = report
        self._numbering = Numbering(report)
        self._labels = labels_for(report)
        # Headings only get ids when there is a TOC or a ref() to link to
        # them, so output for other reports is unchanged.
        has_toc = any(find_tocs(report))
        self._anchors = heading_anchors(report, self._numbering) if has_toc else {}
        for el in iter_elements(report):
            if isinstance(el, Section) and el.label:
                self._anchors[id(el)] = f"sec-{el.label}"
        self._listed = listed_kinds(report)
        self._landscape = not report.page.is_portrait  # already sideways
        parts = [self._cover(report) if report.cover is not None else self._title_block(report, self._labels)]
        self._footnotes: list[str] = []
        for child in report.children:
            parts.append(self._render_element(child))
        if self._footnotes:
            parts.append('<section class="footnotes">\n<hr>\n<ol>\n')
            for n, text in enumerate(self._footnotes, start=1):
                parts.append(
                    f'<li id="fn-{n}">{escape(text)} <a href="#fnref-{n}" '
                    f'class="footnote-back" aria-label="{escape(self._labels["back_to_reference"], quote=True)} {n}">&#8617;&#xFE0E;</a></li>\n'
                )
            parts.append("</ol>\n</section>\n")
        return "".join(parts)

    def _math_scripts(self, report: "Report") -> str:
        if not self.mathjax or not has_math(report):
            return ""
        if isinstance(self.mathjax, Path):
            return mathjax_inline_tags(self.mathjax.read_text(encoding="utf-8"))
        if self.mathjax == "embed":
            return mathjax_inline_tags(fetch_mathjax())
        return mathjax_tags(MATHJAX_URL if self.mathjax is True else str(self.mathjax))

    @staticmethod
    def _title_block(report: "Report", labels: dict) -> str:
        out = f"<h1>{escape(report.title)}</h1>\n"
        meta = []
        if report.subtitle:
            meta.append(f'<div class="subtitle">{escape(report.subtitle)}</div>')
        if report.author:
            meta.append(f"<div><strong>{escape(labels['author'])}:</strong> {escape(report.author)}</div>")
        if report.date:
            meta.append(f"<div><strong>{escape(labels['date'])}:</strong> {escape(report.date)}</div>")
        if meta:
            out += '<div class="report-meta">\n' + "\n".join(meta) + "\n</div>\n"
        return out

    @staticmethod
    def _cover(report: "Report") -> str:
        cover = report.cover
        assert cover is not None
        out = ['<header class="cover">\n<div class="cover-top">\n']
        logo = cover.logo
        if logo is not None:
            if logo.kind == "path":
                src = path_reference(logo.source)
            else:
                src = data_uri(*logo.image_data("png"))
            out.append(
                f'<img class="cover-logo" src="{escape(src, quote=True)}" '
                f'alt="{escape(logo.alt, quote=True)}" style="width:{(logo.width or 1) * 100:g}%">\n'
            )
        if cover.organization:
            out.append(f'<div class="cover-org">{escape(cover.organization)}</div>\n')
        out.append('</div>\n<div class="cover-main">\n')
        out.append(f"<h1>{escape(report.title)}</h1>\n")
        if report.subtitle:
            out.append(f'<div class="cover-subtitle">{escape(report.subtitle)}</div>\n')
        meta = [escape(x) for x in (report.author, report.date) if x]
        if meta:
            out.append('<div class="cover-rule"></div>\n')
            out.append('<div class="cover-meta">' + "<br>\n".join(meta) + "</div>\n")
        out.append("</div>\n")
        if cover.note:
            out.append(f'<div class="cover-note">{escape(cover.note)}</div>\n')
        out.append("</header>\n")
        return "".join(out)

    # -- elements --------------------------------------------------------

    def _render_element(self, el: Element) -> str:
        if isinstance(el, Section):
            level = el._level
            turn = el.landscape and not self._landscape
            self._landscape = self._landscape or turn
            out = [f"<h{level}{self._id(el)}>{self._numbered(el, el.title_parts)}</h{level}>\n"]
            out.extend(self._render_element(child) for child in el.children)
            if turn:
                self._landscape = False
                out = ['<div class="rs-landscape">\n', *out, "</div>\n"]
            return "".join(out)
        if isinstance(el, Heading):
            return f"<h{el.level}{self._id(el)}>{self._numbered(el, el.parts)}</h{el.level}>\n"
        if isinstance(el, Paragraph):
            return f"<p>{self._inline(el.parts)}</p>\n"
        if isinstance(el, Quote):
            return f"<blockquote><p>{self._inline(el.parts)}</p></blockquote>\n"
        if isinstance(el, Equation):
            number = self._numbering.equation_number(el)
            tag = f" \\tag{{{number}}}" if number else ""
            target = f' id="eq-{escape(el.label, quote=True)}"' if el.label else ""
            return f'<div class="equation"{target}>\\[{escape(el.tex)}{tag}\\]</div>\n'
        if isinstance(el, CodeBlock):
            cls = f' class="language-{escape(el.language, quote=True)}"' if el.language else ""
            spans = html_spans(el.source, el.language) if self.highlight else None
            return f"<pre><code{cls}>{spans if spans is not None else escape(el.source)}</code></pre>\n"
        if isinstance(el, ListElement):
            return self._list(el)
        if isinstance(el, DefinitionList):
            if not el.items:
                return ""
            items = "".join(
                f"<dt>{self._inline(term)}</dt>\n<dd>{self._inline(definition)}</dd>\n"
                for term, definition in el.items
            )
            return f"<dl>\n{items}</dl>\n"
        if isinstance(el, TaskList):
            if not el.items:
                return ""
            items = "".join(
                f'<li><input type="checkbox" disabled{" checked" if done else ""}> '
                f"{self._inline(text)}</li>\n"
                for done, text in el.items
            )
            return f'<ul class="task-list">\n{items}</ul>\n'
        if isinstance(el, PageBreak):
            return '<div class="page-break"></div>\n'
        if isinstance(el, Table):
            return self._table(el)
        if isinstance(el, Figure):
            return self._figure(el)
        if isinstance(el, Image):
            title = f' title="{escape(el.title, quote=True)}"' if el.title else ""
            return (
                f'<img src="{escape(el.src, quote=True)}" '
                f'alt="{escape(el.alt, quote=True)}"{title}>\n'
            )
        if isinstance(el, HorizontalRule):
            return "<hr>\n"
        if isinstance(el, Raw):
            return el.content + "\n" if el.format in ("html", "both") else ""
        if isinstance(el, TableOfContents):
            return self._toc(el)
        if isinstance(el, CaptionList):
            return self._caption_list(el)
        if isinstance(el, Callout):
            out = [
                f'<div class="callout callout-{el.kind}">\n',
                f'<p class="callout-title">{escape(callout_title(el, self._labels))}</p>\n',
            ]
            out.extend(self._render_element(child) for child in el.children)
            out.append("</div>\n")
            return "".join(out)
        raise TypeError(f"Cannot render element of type {type(el).__name__}")

    def _numbered(self, el: "Section | Heading", parts: list[InlineContent]) -> str:
        number = self._numbering.section_number(el)
        text = self._inline(parts)
        return f'<span class="section-number">{number}</span> {text}' if number else text

    def _id(self, el: Element) -> str:
        anchor = self._anchors.get(id(el))
        return f' id="{escape(anchor, quote=True)}"' if anchor else ""

    def _toc(self, el: TableOfContents) -> str:
        title = toc_title(el, self._labels)
        label = escape(title or self._labels["contents"], quote=True)
        out = [f'<nav class="toc" aria-label="{label}">\n']
        if title:
            out.append(f'<div class="toc-title">{escape(title)}</div>\n')

        def walk(entries: list[TocEntry]) -> None:
            out.append("<ul>\n")
            for entry in entries:
                anchor = escape(self._anchors[id(entry.element)], quote=True)
                # Links can't nest inside the entry's own <a>; keep their
                # text. Footnote markers belong to the heading, not the TOC.
                parts = map_spans(entry.parts, lambda s: (
                    [] if s.style == "footnote" else list(s.content) if s.style == "link" else [s]
                ))
                number = f'<span class="section-number">{entry.number}</span> ' if entry.number else ""
                out.append(f'<li><a href="#{anchor}">{number}{self._inline(parts)}</a>')
                if entry.children:
                    out.append("\n")
                    walk(entry.children)
                out.append("</li>\n")
            out.append("</ul>\n")

        entries = build_tree(collect_entries(self._report, el.depth, self._numbering))
        if entries:
            walk(entries)
        out.append("</nav>\n")
        return "".join(out)

    def _list(self, el: ListElement) -> str:
        tag = "ol" if el.ordered else "ul"
        start = f' start="{el.start}"' if el.ordered and el.start != 1 else ""
        out = [f"<{tag}{start}>\n"]
        for item in el.items:
            if isinstance(item, ListElement):
                # Nested list lives inside the preceding <li> per HTML spec;
                # emit as its own item if there is no preceding one.
                nested = self._list(item)
                if out[-1].endswith("</li>\n"):
                    out[-1] = out[-1][: -len("</li>\n")] + "\n" + nested + "</li>\n"
                else:
                    out.append(f"<li>{nested}</li>\n")
            else:
                out.append(f"<li>{self._inline(item)}</li>\n")
        out.append(f"</{tag}>\n")
        return "".join(out)

    def _caption_list(self, el: CaptionList) -> str:
        items = self._numbering.captioned[el.kind]
        if not items:
            return ""
        title = caption_list_title(el, self._labels)
        label = escape(title or self._labels[f"list_of_{el.kind}s"], quote=True)
        out = [f'<nav class="toc" aria-label="{label}">\n']
        if title:
            out.append(f'<div class="toc-title">{escape(title)}</div>\n')
        out.append("<ul>\n")
        out.extend(
            f'<li><a href="#{self._target(item)}">{self._numbering.caption_label(item)}: '
            f"{escape(item.caption)}</a></li>\n"
            for item in items
        )
        out.append("</ul>\n</nav>\n")
        return "".join(out)

    def _target(self, el: "Figure | Table") -> str:
        """The id of a figure or table that something links to, or ``""``."""
        kind = "figure" if isinstance(el, Figure) else "table"
        if el.label:
            return f"{HTML_PREFIXES[kind]}-{escape(el.label, quote=True)}"
        number = self._numbering.number(el)
        return f"{kind}-{number}" if number and kind in self._listed else ""

    def _target_id(self, el: "Figure | Table") -> str:
        target = self._target(el)
        return f' id="{target}"' if target else ""

    def _caption(self, el: "Figure | Table") -> str:
        label = self._numbering.caption_label(el)
        return f'<span class="caption-label">{label}:</span> {escape(el.caption)}'

    def _figure(self, el: Figure) -> str:
        if el.kind == "path":
            src = path_reference(el.source)
        else:
            src = data_uri(*el.image_data("png"))
        style = f' style="width:{el.width * 100:g}%"' if el.width else ""
        out = [
            f"<figure{self._target_id(el)}>\n",
            f'<img src="{escape(src, quote=True)}" alt="{escape(el.alt, quote=True)}"{style}>\n',
        ]
        if el.caption:
            out.append(f"<figcaption>{self._caption(el)}</figcaption>\n")
        out.append("</figure>\n")
        return "".join(out)

    def _table(self, el: Table) -> str:
        cls = ' class="striped"' if el.striped else ""
        out = [f"<table{self._target_id(el)}{cls}>\n"]
        if el.caption:
            out.append(f"<caption>{self._caption(el)}</caption>\n")
        if el.widths:
            out.append("<colgroup>")
            out.extend(f'<col style="width:{w * 100:.4g}%">' for w in el.widths)
            out.append("</colgroup>\n")
        out.append("<thead>\n<tr>")
        if el.header_groups:
            for _, parts, colspan in el.header_groups:
                span = f' colspan="{colspan}" scope="colgroup"' if colspan > 1 else ""
                out.append(f'<th{span} style="text-align:center">{self._inline(parts)}</th>')
            out.append("</tr>\n<tr>")
        for header, align in zip(el.headers, el.align):
            out.append(f'<th style="text-align:{align}">{self._inline(header)}</th>')
        out.append("</tr>\n</thead>\n<tbody>\n")
        for i in range(len(el.rows)):
            out.append("<tr>")
            for j, cell, rowspan, colspan in el.row_cells(i):
                out.append(self._td(cell, el.align[j], el.style_at(i, j), rowspan, colspan))
            out.append("</tr>\n")
        out.append("</tbody>\n")
        if el.footer is not None:
            out.append("<tfoot>\n<tr>")
            for j, cell, colspan in el.footer_cells():
                out.append(self._td(cell, el.align[j], el.footer_styles.get(j, CellStyle()), 1, colspan))
            out.append("</tr>\n</tfoot>\n")
        out.append("</table>\n")
        return "".join(out)

    def _td(self, parts: list[InlineContent], align: str, style: CellStyle,
            rowspan: int = 1, colspan: int = 1) -> str:
        # Named colours are classes, so they follow the theme; hex values
        # are inline styles.
        classes, css = [], [f"text-align:{align}"]
        if style.bold:
            classes.append("cell-bold")
        for value, prefix, prop in ((style.color, "cell-", "color"), (style.background, "cell-bg-", "background")):
            if value is None:
                continue
            if value.startswith("#"):
                css.append(f"{prop}:{value}")
            else:
                classes.append(prefix + value)
        cls = f' class="{" ".join(classes)}"' if classes else ""
        cls += f' rowspan="{rowspan}"' if rowspan > 1 else ""
        cls += f' colspan="{colspan}"' if colspan > 1 else ""
        return f'<td{cls} style="{";".join(css)}">{self._inline(parts)}</td>'

    # -- inline ----------------------------------------------------------

    def _inline(self, parts: list[InlineContent]) -> str:
        out = []
        for part in parts:
            if isinstance(part, Inline):
                out.append(self._span(part))
            else:
                out.append(escape(str(part)))
        return "".join(out)

    def _span(self, span: Inline) -> str:
        text = self._inline(list(span.children)) if span.children else escape(span.text)
        if span.style == "bold":
            return f"<strong>{text}</strong>"
        if span.style == "italic":
            return f"<em>{text}</em>"
        if span.style == "code":
            return f"<code>{text}</code>"
        if span.style == "math":
            return f'<span class="math">\\({text}\\)</span>'
        if span.style == "link":
            return f'<a href="{escape(span.href, quote=True)}">{text}</a>'
        if span.style == "break":
            return "<br>\n"
        if span.style == "strike":
            return f"<del>{text}</del>"
        if span.style in ("sub", "sup"):
            return f"<{span.style}>{text}</{span.style}>"
        if span.style == "ref":
            kind, _ = self._numbering.resolve(span.href)
            prefix = HTML_PREFIXES[kind]
            text = escape(self._numbering.ref_text(span.href, span.text))
            return f'<a href="#{prefix}-{escape(span.href, quote=True)}" class="ref">{text}</a>'
        if span.style == "footnote":
            self._footnotes.append(span.text)
            n = len(self._footnotes)
            return (
                f'<sup class="footnote-ref"><a href="#fn-{n}" id="fnref-{n}">{n}</a></sup>'
            )
        return text
