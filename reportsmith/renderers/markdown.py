"""Markdown renderer."""

from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Optional, Union

from ..elements import (
    Callout,
    CaptionList,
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
from ..assets import Assets, data_uri, path_reference
from ..inline import Inline, InlineContent, has_span
from ..labels import caption_list_title, labels_for, toc_title
from ..numbering import Numbering
from ..toc import TocEntry, build_tree, collect_entries, heading_anchors, plain_text

if TYPE_CHECKING:
    from ..report import Report

_ALIGN_MARKERS = {"left": ":---", "center": ":---:", "right": "---:"}


class MarkdownRenderer:
    """Renders a Report to GitHub-flavored Markdown.

    Figures generated from plots or bytes are written as image files into
    ``assets_dir`` when given (referenced as ``assets_url`` + file name,
    default the directory path); otherwise they are embedded as data URIs.
    """

    def __init__(
        self,
        assets_dir: Optional[Union[str, Path]] = None,
        assets_url: Optional[str] = None,
        front_matter: bool = False,
    ):
        self.assets_dir = assets_dir
        self.assets_url = assets_url
        self.front_matter = front_matter

    def render(self, report: "Report") -> str:
        self._report = report
        self._numbering = Numbering(report)
        self._labels = labels_for(report)
        self._assets = Assets(self.assets_dir, self.assets_url) if self.assets_dir is not None else None
        self._anchors = heading_anchors(report, self._numbering)
        self._footnotes: list[str] = []
        blocks: list[str] = [self._front_matter(report)] if self.front_matter else []
        if report.cover is not None:
            blocks.extend(self._cover(report))
        else:
            blocks.append(f"# {report.title}")
            meta = self._metadata_lines(report)
            if meta:
                blocks.append("\n".join(meta))
        for child in report.children:
            blocks.extend(self._render_element(child))
        if self._footnotes:
            # GFM footnote definitions; continuation lines are indented.
            blocks.append("\n".join(
                f"[^{n}]: " + text.replace("\n", "\n    ")
                for n, text in enumerate(self._footnotes, start=1)
            ))
        return "\n\n".join(blocks) + "\n"

    @staticmethod
    def _front_matter(report: "Report") -> str:
        # JSON strings and lists are valid YAML, and handle all quoting.
        fields = [
            ("title", report.title),
            ("subtitle", report.subtitle),
            ("author", report.author),
            ("date", report.date),
            ("description", report.description),
            ("keywords", report.keywords),
            ("lang", report.language),
        ]
        lines = [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in fields if value]
        return "---\n" + "\n".join(lines) + "\n---"

    def _cover(self, report: "Report") -> list[str]:
        # Markdown has no pages: the cover is a title area, then a page
        # break for renderers that keep HTML styles (as with page_break()).
        cover = report.cover
        assert cover is not None
        blocks = []
        if cover.logo is not None:
            blocks.append(self._figure(cover.logo))
        if cover.organization:
            blocks.append(f"**{cover.organization}**")
        blocks.append(f"# {report.title}")
        meta = self._metadata_lines(report)
        if meta:
            blocks.append("\n".join(meta))
        if cover.note:
            blocks.append(f"*{cover.note}*")
        blocks.append('<div style="break-after: page"></div>')
        return blocks

    def _metadata_lines(self, report: "Report") -> list[str]:
        lines = []
        if report.subtitle:
            lines.append(f"*{report.subtitle}*  ")
        if report.author:
            lines.append(f"**{self._labels['author']}:** {report.author}  ")
        if report.date:
            lines.append(f"**{self._labels['date']}:** {report.date}  ")
        return lines

    # -- elements --------------------------------------------------------

    def _render_element(self, el: Element) -> list[str]:
        if isinstance(el, Section):
            blocks = [f"{'#' * el._level} {self._numbered(el, el.title_parts)}"]
            for child in el.children:
                blocks.extend(self._render_element(child))
            return blocks
        if isinstance(el, Heading):
            return [f"{'#' * el.level} {self._numbered(el, el.parts)}"]
        if isinstance(el, Paragraph):
            return [self._inline(el.parts)]
        if isinstance(el, Quote):
            text = self._inline(el.parts)
            return ["\n".join(f"> {line}" for line in text.splitlines() or [""])]
        if isinstance(el, Equation):
            # GitHub (and MathJax/KaTeX-based renderers) typeset $$...$$.
            number = self._numbering.equation_number(el)
            tag = f" \\tag{{{number}}}" if number else ""
            return [f"$$\n{el.tex}{tag}\n$$"]
        if isinstance(el, CodeBlock):
            fence = "```"
            # Widen the fence if the source itself contains backtick fences.
            while fence in el.source:
                fence += "`"
            return [f"{fence}{el.language}\n{el.source}\n{fence}"]
        if isinstance(el, ListElement):
            return ["\n".join(self._list_lines(el))]
        if isinstance(el, DefinitionList):
            # Markdown has no standard definition-list syntax; a bulleted
            # "**Term**: definition" reads well everywhere.
            return ["\n".join(
                f"- {self._term(term)}: {self._inline(definition)}" for term, definition in el.items
            )] if el.items else []
        if isinstance(el, TaskList):
            return ["\n".join(
                f"- [{'x' if done else ' '}] {self._inline(text)}" for done, text in el.items
            )] if el.items else []
        if isinstance(el, PageBreak):
            # Invisible on GitHub; a page break where the HTML keeps styles.
            return ['<div style="break-after: page"></div>']
        if isinstance(el, Table):
            return [self._table(el)]
        if isinstance(el, Figure):
            return [self._figure(el)]
        if isinstance(el, Image):
            title = f' "{el.title}"' if el.title else ""
            return [f"![{el.alt}]({el.src}{title})"]
        if isinstance(el, HorizontalRule):
            return ["---"]
        if isinstance(el, Raw):
            return [el.content] if el.format in ("markdown", "both") else []
        if isinstance(el, TableOfContents):
            return self._toc(el)
        if isinstance(el, CaptionList):
            items = self._numbering.captioned[el.kind]
            title = caption_list_title(el, self._labels)
            lines = "\n".join(f"- {self._numbering.caption_label(item)}: {item.caption}" for item in items)
            return ([f"**{title}**"] if title else []) + [lines] if items else []
        if isinstance(el, Callout):
            return [self._callout(el)]
        raise TypeError(f"Cannot render element of type {type(el).__name__}")

    def _callout(self, el: Callout) -> str:
        # GitHub alert syntax; other renderers show it as a block quote.
        # Alerts have no custom titles, so a title becomes a bold first line.
        lines = [f"[!{el.kind.upper()}]"]
        if el.title:
            lines.append(f"**{el.title}**")
        blocks = [b for child in el.children for b in self._render_element(child)]
        if blocks:
            if el.title:
                lines.append("")
            lines.extend("\n\n".join(blocks).split("\n"))
        return "\n".join(f"> {line}" if line else ">" for line in lines)

    def _toc(self, el: TableOfContents) -> list[str]:
        title = toc_title(el, self._labels)
        blocks = [f"**{title}**"] if title else []
        lines: list[str] = []

        def walk(entries: list[TocEntry], indent: int) -> None:
            for entry in entries:
                # Plain text: inline markup can't nest inside link text.
                text = plain_text(entry.parts).replace("[", r"\[").replace("]", r"\]")
                if entry.number:
                    text = f"{entry.number} {text}"
                anchor = self._anchors[id(entry.element)]
                lines.append(f"{'  ' * indent}- [{text}](#{anchor})")
                walk(entry.children, indent + 1)

        walk(build_tree(collect_entries(self._report, el.depth, self._numbering)), 0)
        if lines:
            blocks.append("\n".join(lines))
        return blocks

    def _figure(self, el: Figure) -> str:
        if el.kind == "path":
            url = path_reference(el.source).replace(" ", "%20")
        else:
            data, fmt = el.image_data("png")
            url = self._assets.write(data, fmt) if self._assets else data_uri(data, fmt)
        block = f"![{el.alt}]({url})"
        if el.caption:
            block += f"\n\n*{self._numbering.caption_label(el)}: {el.caption}*"
        return block

    def _numbered(self, el: "Section | Heading", parts: list[InlineContent]) -> str:
        number = self._numbering.section_number(el)
        text = self._inline(parts)
        return f"{number} {text}" if number else text

    def _term(self, parts: list[InlineContent]) -> str:
        text = self._inline(parts)
        # Bolding a term that already contains bold would break the markers.
        if has_span(parts, "bold"):
            return text
        return f"**{text}**"

    def _list_lines(self, el: ListElement, pad: str = "") -> list[str]:
        lines: list[str] = []
        marker = f"{el.start}." if el.ordered else "-"
        counter = el.start - 1
        for item in el.items:
            if isinstance(item, ListElement):
                # Indented to the text of the item it belongs to, which is
                # further in after "1." than after "-".
                lines.extend(self._list_lines(item, pad + " " * (len(marker) + 1)))
            else:
                counter += 1
                marker = f"{counter}." if el.ordered else "-"
                lines.append(f"{pad}{marker} {self._inline(item)}")
        return lines

    def _table(self, el: Table) -> str:
        def cell(parts: list[InlineContent]) -> str:
            # Pipes break table syntax; newlines become <br> inside cells.
            return self._inline(parts).replace("|", "\\|").replace("  \n", "\n").replace("\n", "<br>")

        def styled(parts: list[InlineContent], bold: bool) -> str:
            # Markdown can show bold, but not colours or backgrounds.
            text = cell(parts)
            return self._term(parts).replace("|", "\\|").replace("  \n", "\n").replace("\n", "<br>") if bold and text else text

        headers = [cell(h) for h in el.headers]
        for j, parts, colspan in el.header_groups:
            # Markdown has one header row: name the group in each column.
            group = cell(parts)
            for k in range(j, j + colspan):
                headers[k] = f"{group}: {headers[k]}" if group and headers[k] else group or headers[k]
        lines = ["| " + " | ".join(headers) + " |"]
        lines.append("| " + " | ".join(_ALIGN_MARKERS[a] for a in el.align) + " |")
        for i, row in enumerate(el.rows):
            lines.append("| " + " | ".join(
                styled(c, el.style_at(i, j).bold) for j, c in enumerate(row)
            ) + " |")
        if el.footer is not None:
            # No footer syntax in Markdown: a bold last row.
            lines.append("| " + " | ".join(styled(c, True) for c in el.footer) + " |")
        table = "\n".join(lines)
        if el.caption:
            table += f"\n\n*{self._numbering.caption_label(el)}: {el.caption}*"
        return table

    # -- inline ----------------------------------------------------------

    def _inline(self, parts: list[InlineContent]) -> str:
        out = []
        for part in parts:
            if isinstance(part, Inline):
                out.append(self._span(part))
            else:
                out.append(str(part))
        return "".join(out)

    def _span(self, span: Inline) -> str:
        text = self._inline(list(span.content))
        if span.style == "bold":
            return f"**{text}**"
        if span.style == "italic":
            return f"*{text}*"
        if span.style == "code":
            return f"`{span.text}`"
        if span.style == "math":
            return f"${span.text}$"
        if span.style == "link":
            return f"[{text}]({span.href})"
        if span.style == "strike":
            return f"~~{text}~~"
        if span.style in ("sub", "sup"):
            # No Markdown syntax; GitHub and most renderers accept the tags.
            inner = text if span.children else escape(span.text, quote=False)
            return f"<{span.style}>{inner}</{span.style}>"
        if span.style == "break":
            return "  \n"
        if span.style == "ref":
            return self._numbering.ref_text(span.href, span.text)
        if span.style == "footnote":
            self._footnotes.append(span.text)
            return f"[^{len(self._footnotes)}]"
        return span.text
