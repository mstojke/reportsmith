"""Reads Markdown into report elements, for ``report.markdown(...)``.

Covers CommonMark's everyday syntax and GitHub's additions (tables, task
lists, strikethrough, alerts, footnotes, math), and Pandoc's way to caption,
label and refer to things: ``![Sales](sales.png){#fig:sales}``,
``Table: Sales {#tbl:sales}``, ``[@fig:sales]``. What a report has no element
for is simplified rather than lost: see :func:`add_markdown`.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from html import unescape
from typing import Any, Optional, Union

from .elements import (
    CALLOUT_KINDS,
    Callout,
    CodeBlock,
    Container,
    Element,
    Equation,
    Figure,
    HorizontalRule,
    Image,
    ListElement,
    PageBreak,
    Paragraph,
    Quote,
    Table,
    TaskList,
)
from .inline import (
    LINE_BREAK,
    Inline,
    InlineContent,
    bold,
    code,
    footnote,
    italic,
    iter_spans,
    link,
    map_spans,
    math,
    ref,
    strike,
    sub,
    sup,
)
from .toc import plain_text

_MAX_NESTING = 12  # quotes and lists nested deeper are read as text

_FENCE = re.compile(r"( {0,3})(`{3,}|~{3,})[ \t]*(.*)")
_RULE = re.compile(r" {0,3}([-*_])[ \t]*(?:\1[ \t]*){2,}")
_SETEXT = re.compile(r" {0,3}(=+|-+)[ \t]*")
_QUOTE = re.compile(r" {0,3}> ?")
_ALERT = re.compile(r"\[!(\w+)\][ \t]*")
_ITEM = re.compile(r"( *)([-*+]|\d{1,9}[.)])(?:( +)(.*)|$)")
_TASK = re.compile(r"\[([ xX])\][ \t]+(.*)", re.DOTALL)
_LINK_DEF = re.compile(r" {0,3}\[([^\[\]^][^\[\]]*)\]:[ \t]*(<[^<>]*>|\S+)(?:[ \t]+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?[ \t]*")
_NOTE_DEF = re.compile(r" {0,3}\[\^([^\]\s]+)\]:[ \t]*(.*)")
_TABLE_RULE = re.compile(r" {0,3}\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*")
_COMMENT = re.compile(r" {0,3}<!--")
_PAGE_BREAK = re.compile(r'[ \t]*<div style="(?:break|page-break)-after: ?(?:page|always);?"></div>[ \t]*')
# One of the attributes in {#label .class key=value}
_ATTRIBUTE = re.compile(
    r"""#([A-Za-z0-9][\w.:-]*)|\.([A-Za-z][\w-]*)|([A-Za-z][\w-]*)=(?:"([^"]*)"|'([^']*)'|([^\s"']+))""", re.ASCII
)
_TABLE_CAPTION = re.compile(r" {0,3}(?:[Tt]able)?:[ \t]+(\S.*)")
_TAG = re.compile(r"\\tag\{[^{}]*\}\s*$")


@dataclass
class _Block:
    kind: str
    text: str = ""
    level: int = 0  # heading level, or a list's first number
    ordered: bool = False
    children: list[Any] = field(default_factory=list)  # blocks; or a list's items; or table rows
    align: list[str] = field(default_factory=list)
    label: str = ""  # for references
    options: dict[str, str] = field(default_factory=dict)  # other attributes; classes are ".name"
    caption: str = ""  # of a table


# -- blocks ------------------------------------------------------------------


class _Parser:
    """Splits Markdown into blocks, collecting link and footnote definitions
    on the way (they may come after their use)."""

    def __init__(self, use_math: bool) -> None:
        self.math = use_math
        self.links: dict[str, str] = {}
        self.notes: dict[str, str] = {}
        self.labels: set[str] = set()

    def _attributes(self, text: str) -> tuple[str, str, dict[str, str]]:
        """Split ``{#label .class key=value}`` off the end of some text.

        Read piece by piece rather than with one regular expression, which
        could take very long on text made to be hard to match.
        """
        stripped = text.rstrip(" \t")
        start = stripped.rfind("{")
        inner = stripped[start + 1:-1].strip(" \t")
        before = text[:max(start, 0)].rstrip(" \t")
        if start < 0 or not stripped.endswith("}") or "}" in inner or not inner or before.endswith("\\"):
            return text, "", {}
        label, options = "", {}
        i = 0
        while i < len(inner):
            match = _ATTRIBUTE.match(inner, i)
            if match is None or inner[match.end():match.end() + 1] not in ("", " ", "\t"):
                return text, "", {}  # just text in braces
            name, css_class, key, *values = match.groups(default="")
            if name:
                label = name
            else:
                options[f".{css_class}" if css_class else key.lower()] = "".join(values)
            i = match.end()
            while inner[i:i + 1] in (" ", "\t"):
                i += 1
        if label:
            self.labels.add(label)
        return before, label, options

    def _heading(self, text: str, level: int) -> _Block:
        text, label, options = self._attributes(text)
        return _Block("heading", text, level=level, label=label, options=options)

    def parse(self, lines: list[str], depth: int = 0) -> list[_Block]:
        blocks: list[_Block] = []
        paragraph: list[str] = []

        def flush() -> None:
            if paragraph:
                text = "\n".join(paragraph)
                image, label, options = self._attributes(text) if text.startswith("![") else ("", "", {})
                if label or options:
                    # The source is kept, in case it is more than one image.
                    blocks.append(_Block("figure", image, children=[text], label=label, options=options))
                else:
                    blocks.append(_Block("paragraph", text))
                paragraph.clear()

        i = 0
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                flush()
                i += 1
                continue
            if paragraph:
                match = _SETEXT.fullmatch(line)
                if match:
                    text = "\n".join(paragraph)
                    paragraph.clear()
                    blocks.append(self._heading(text, 1 if match.group(1)[0] == "=" else 2))
                    i += 1
                    continue
            elif line.startswith("    "):
                j = i
                while j < len(lines) and (lines[j].startswith("    ") or not lines[j].strip()):
                    j += 1
                source = "\n".join(x[4:] for x in lines[i:j]).rstrip()
                blocks.append(_Block("code", source))
                i = j
                continue
            elif self._definition(lines, i):
                i = self._definition(lines, i)
                continue
            end = self._block(lines, i, depth, blocks, flush, bool(paragraph))
            if end is None:
                paragraph.append(line.lstrip())
                i += 1
            else:
                i = end
        flush()
        return blocks

    def _definition(self, lines: list[str], i: int) -> int:
        """Read a link or footnote definition; returns the line after it, or 0."""
        note = _NOTE_DEF.fullmatch(lines[i])
        if note:
            text = [note.group(2)]
            i += 1
            while i < len(lines) and (
                lines[i].startswith(("    ", "  ")) and lines[i].strip()
                or (not lines[i].strip() and i + 1 < len(lines) and lines[i + 1].startswith("    "))
            ):
                text.append(lines[i].strip())
                i += 1
            self.notes.setdefault(note.group(1).casefold(), " ".join(t for t in text if t))
            return i
        match = _LINK_DEF.fullmatch(lines[i])
        if match:
            target = match.group(2)
            self.links.setdefault(_key(match.group(1)), target[1:-1] if target.startswith("<") else target)
            return i + 1
        return 0

    def _block(self, lines: list[str], i: int, depth: int, blocks: list[_Block], flush: Any,
               in_paragraph: bool) -> Optional[int]:
        """Read the block starting at line ``i`` (anything but a paragraph)
        into ``blocks``; returns the line after it, or None if there is none."""
        line = lines[i]
        heading = _heading_line(line)
        if heading:
            flush()
            blocks.append(self._heading(*heading))
            return i + 1
        match = _FENCE.fullmatch(line)
        if match and not (match.group(2)[0] == "`" and "`" in match.group(3)):
            flush()
            indent, fence, info = len(match.group(1)), match.group(2), match.group(3).strip()
            close = re.compile(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*")
            j = i + 1
            source = []
            while j < len(lines) and not close.fullmatch(lines[j]):
                source.append(_dedent(lines[j], indent))
                j += 1
            language = unescape(info.split()[0]) if info else ""
            if language == "math" and self.math and "".join(source).strip():
                blocks.append(_Block("math", "\n".join(source)))
            else:
                blocks.append(_Block("code", "\n".join(source)))
                blocks[-1].align = [language]
            return j + 1
        if _RULE.fullmatch(line):
            flush()
            blocks.append(_Block("rule"))
            return i + 1
        if _PAGE_BREAK.fullmatch(line):
            flush()
            blocks.append(_Block("page break"))
            return i + 1
        if _COMMENT.match(line) and not in_paragraph:
            j = i
            while j < len(lines) and "-->" not in lines[j]:
                j += 1
            rest = lines[j].split("-->", 1)[1] if j < len(lines) else ""
            if j < len(lines) and not rest.strip():
                return j + 1
            return None
        if self.math and line.strip().startswith("$$"):
            end = self._math(lines, i, blocks, flush)
            if end is not None:
                return end
        if _QUOTE.match(line) and depth < _MAX_NESTING:
            flush()
            return self._quote(lines, i, depth, blocks)
        if i + 1 < len(lines) and "|" in line and _TABLE_RULE.fullmatch(lines[i + 1]):
            end = self._table(lines, i, blocks, flush)
            if end is not None:
                return end
        match = _ITEM.fullmatch(line)
        if match and depth < _MAX_NESTING:
            # Inside a paragraph, only a list that clearly starts one does:
            # not "1986. A great year" at the start of a wrapped line.
            marker = match.group(2)
            if not in_paragraph or (match.group(4) and (not marker[0].isdigit() or marker[:-1] == "1")):
                flush()
                return self._list(lines, i, depth, blocks)
        return None

    def _math(self, lines: list[str], i: int, blocks: list[_Block], flush: Any) -> Optional[int]:
        text = lines[i].strip()[2:]
        j = i
        while "$$" not in text:
            j += 1
            if j >= len(lines) or not lines[j].strip():
                return None
            text += "\n" + lines[j]
        tex, rest = text.split("$$", 1)
        rest, label, _ = self._attributes(rest)
        if rest.strip() or not tex.strip():
            return None
        flush()
        blocks.append(_Block("math", tex, label=label))
        return j + 1

    def _quote(self, lines: list[str], i: int, depth: int, blocks: list[_Block]) -> int:
        inner: list[str] = []
        while i < len(lines):
            match = _QUOTE.match(lines[i])
            if match:
                inner.append(lines[i][match.end():])
            elif not (lines[i].strip() and inner and inner[-1].strip()) or self._interrupts(lines, i):
                break
            else:
                inner.append(lines[i].lstrip())  # a wrapped line without its ">"
            i += 1
        alert = _ALERT.fullmatch(inner[0].strip())
        if alert and alert.group(1).lower() in CALLOUT_KINDS:
            blocks.append(_Block("alert", alert.group(1).lower(), children=self.parse(inner[1:], depth + 1)))
        else:
            blocks.append(_Block("quote", children=self.parse(inner, depth + 1)))
        return i

    @staticmethod
    def _interrupts(lines: list[str], i: int) -> bool:
        """Whether a line starts a new block rather than continuing a paragraph."""
        line = lines[i]
        item = _ITEM.fullmatch(line)
        return bool(
            _heading_line(line) or _FENCE.fullmatch(line) or _RULE.fullmatch(line) or _QUOTE.match(line)
            or (item and item.group(4))
        )

    def _list(self, lines: list[str], i: int, depth: int, blocks: list[_Block]) -> int:
        first = _ITEM.fullmatch(lines[i])
        assert first is not None
        base = len(first.group(1))
        kind = first.group(2)[-1]  # "-", "*", "+", "." or ")"
        ordered = first.group(2)[0].isdigit()
        out = _Block("list", ordered=ordered, level=int(first.group(2)[:-1]) if ordered else 1)
        while i < len(lines):
            match = _ITEM.fullmatch(lines[i])
            if not match or match.group(2)[-1] != kind or len(match.group(1)) >= base + 2 or _RULE.fullmatch(lines[i]):
                break
            spaces = len(match.group(3) or " ")
            content = len(match.group(1)) + len(match.group(2)) + (spaces if spaces <= 4 else 1)
            item = [(" " * (spaces - 1) if spaces > 4 else "") + (match.group(4) or "")]
            i += 1
            while i < len(lines):
                line = lines[i]
                indent = len(line) - len(line.lstrip())
                if not line.strip():
                    item.append("")
                elif indent >= content:
                    item.append(line[content:])
                elif indent >= base + 2 and _ITEM.fullmatch(line):
                    # Nested by two spaces, even under "1. " (which strictly
                    # takes three): common, and clear enough.
                    item.append(line.lstrip())
                    i += 1
                    while i < len(lines) and lines[i].strip() and (
                        len(lines[i]) - len(lines[i].lstrip()) > indent
                    ):
                        item.append(lines[i][indent:])
                        i += 1
                    continue
                elif item[-1].strip() and not self._interrupts(lines, i):
                    item.append(line.lstrip())  # a wrapped line
                else:
                    break
                i += 1
            while len(item) > 1 and not item[-1].strip():
                item.pop()
            out.children.append(self.parse(item, depth + 1))
        blocks.append(out)
        return i

    def _table(self, lines: list[str], i: int, blocks: list[_Block], flush: Any) -> Optional[int]:
        headers = _cells(lines[i])
        rules = _cells(lines[i + 1])
        if len(headers) != len(rules):
            return None
        flush()
        align = [
            "center" if r.startswith(":") and r.endswith(":") else "right" if r.endswith(":") else "left"
            for r in rules
        ]
        rows = [headers]
        i += 2
        while i < len(lines) and "|" in lines[i]:
            cells = _cells(lines[i])[:len(headers)]
            rows.append(cells + [""] * (len(headers) - len(cells)))
            i += 1
        table = _Block("table", children=rows, align=align)
        # A caption: "Table: Sales" or ": Sales" after the table, or a
        # paragraph starting "Table:" before it.
        j = i
        while j < len(lines) and not lines[j].strip():
            j += 1
        match = _TABLE_CAPTION.fullmatch(lines[j]) if j < len(lines) else None
        caption = ""
        if match:
            caption = match.group(1)
            i = j + 1
            while i < len(lines) and lines[i].strip() and not self._interrupts(lines, i):
                caption += " " + lines[i].strip()
                i += 1
        elif blocks and blocks[-1].kind == "paragraph" and blocks[-1].text.lower().startswith("table:"):
            match = _TABLE_CAPTION.fullmatch(blocks[-1].text.replace("\n", " "))
            if match:
                caption = match.group(1)
                blocks.pop()
        table.caption, table.label, table.options = self._attributes(caption)
        blocks.append(table)
        return i


def _heading_line(line: str) -> Optional[tuple[str, int]]:
    """The (text, level) of a ``## Heading`` line, without any closing ``#``s,
    or None for another line. Not a regular expression, which would take very
    long on a line with a long run of spaces."""
    marks = line.lstrip(" ")
    rest = marks.lstrip("#")
    level = len(marks) - len(rest)
    if len(line) - len(marks) > 3 or not 1 <= level <= 6 or (rest and rest[0] not in " \t"):
        return None
    text = rest.strip(" \t")
    unclosed = text.rstrip("#")
    if not unclosed or unclosed[-1] in " \t":  # "#"s right after a word belong to it
        text = unclosed.rstrip(" \t")
    return text, level


def _dedent(line: str, n: int) -> str:
    return line[min(n, len(line) - len(line.lstrip(" "))):]


def _cells(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if re.search(r"(?<!\\)\|$", line):
        line = line[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def _key(label: str) -> str:
    return " ".join(label.split()).casefold()


# -- inline ------------------------------------------------------------------


@dataclass
class _Delimiter:
    char: str
    count: int
    opens: bool
    closes: bool
    size: int = 0  # the run's full length, before any of it is paired up

    def __post_init__(self) -> None:
        self.size = self.count


@dataclass
class _Bracket:
    image: bool
    active: bool = True


_Node = Union[str, Inline, _Delimiter, _Bracket]

_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
_CODE = re.compile(r"`+")
_AUTOLINK = re.compile(r"<([A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*)>|<([\w.+-]+@[\w-]+(?:\.[\w-]+)+)>")
_URL = re.compile(r"https?://[^\s<>]+")
_SCRIPT = re.compile(r"<(sub|sup)>")
_BR = re.compile(r"<br\s*/?>\n?")
_ENTITY = re.compile(r"&(?:#\d{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")
# As in Pandoc: no space inside the dollars, and no digit after the closing
# one, so "$5 and $10" is money.
_MATH = re.compile(r"\$(?=[^\s$])((?:\\.|[^\\$])*?)(?<=\S)\$(?!\d)", re.DOTALL)
_REFS = re.compile(r"\[(@[A-Za-z0-9][\w.:-]*(?:\s*;\s*@[A-Za-z0-9][\w.:-]*)*)\]", re.ASCII)
_REF = re.compile(r"@([A-Za-z0-9](?:[\w.:-]*\w)?)", re.ASCII)
_REF_PREFIXES = ("fig:", "tbl:", "tab:", "sec:", "eq:")
_BREAK = re.compile(r"(?: {2,}|\\)\n *")
_NOTE_REF = re.compile(r"\[\^([^\]\s]+)\]")
_DESTINATION = re.compile(
    r"\(\s*(?:<([^<>\n]*)>|((?:\\.|[^\s()\\]|\((?:\\.|[^\s()\\])*\))*))"
    r"(?:\s+(?:\"((?:\\.|[^\"\\])*)\"|'((?:\\.|[^'\\])*)'))?\s*\)"
)
_LABEL = re.compile(r"\[([^\[\]]*)\]")
_SPECIAL = re.compile(r"[\\`<&$\[\]!*_~@\n ]|h(?=ttps?://)")
_SAFE_SCHEMES = ("http", "https", "mailto", "tel", "ftp")
_REMOTE = re.compile(r"(?:https?:)?//|data:", re.IGNORECASE)
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
_STYLES = {"*": (italic, bold), "_": (italic, bold), "~": (strike, strike)}


_NO_LABELS: set[str] = set()


class _Inliner:
    def __init__(self, parser: _Parser) -> None:
        self.links = parser.links
        self.notes = parser.notes
        self.math = parser.math
        self.labels = parser.labels

    def parse(self, text: str) -> list[InlineContent]:
        return _emphasis(self._nodes(text.strip()))

    def _nodes(self, text: str) -> list[_Node]:
        nodes: list[_Node] = []
        brackets: list[int] = []  # where the open brackets are in nodes
        i = 0
        while i < len(text):
            special = _SPECIAL.search(text, i)
            if special is None:
                nodes.append(text[i:])
                break
            if special.start() > i:
                nodes.append(text[i:special.start()])
                i = special.start()
            i = self._node(text, i, nodes, brackets)
        return nodes

    def _node(self, text: str, i: int, nodes: list[_Node], brackets: list[int]) -> int:
        """Read one piece of syntax at ``i``; returns the position after it."""
        char = text[i]
        if char in " \\\n":
            match = _BREAK.match(text, i)
            if match:
                nodes.append(LINE_BREAK)
                return match.end()
            if char == "\n":
                nodes.append(" ")
                return i + 1
            match = _ESCAPE.match(text, i)
            if match:
                nodes.append(match.group(1))
                return match.end()
        elif char == "`":
            match = _CODE.match(text, i)
            assert match is not None
            ticks = match.group()
            close = re.compile(rf"(?<!`){ticks}(?!`)").search(text, match.end())
            if close is None:
                nodes.append(ticks)
                return match.end()
            source = text[match.end():close.start()].replace("\n", " ")
            if source.startswith(" ") and source.endswith(" ") and source.strip():
                source = source[1:-1]
            nodes.append(code(source))
            return close.end()
        elif char == "<":
            match = _AUTOLINK.match(text, i)
            if match:
                url = match.group(1) or f"mailto:{match.group(2)}"
                nodes.extend(_link([match.group(1) or match.group(2)], url))
                return match.end()
            match = _BR.match(text, i)
            if match:
                nodes.append(LINE_BREAK)
                return match.end()
            match = _SCRIPT.match(text, i)
            end = text.find(f"</{match.group(1)}>", match.end()) if match else -1
            if match and end >= 0:
                nodes.append((sub if match.group(1) == "sub" else sup)(self.parse(text[match.end():end])))
                return end + len("</sub>")
        elif char == "&":
            match = _ENTITY.match(text, i)
            if match:
                nodes.append(unescape(match.group()))
                return match.end()
        elif char == "$" and self.math:
            match = _MATH.match(text, i)
            if match:
                nodes.append(math(match.group(1)))
                return match.end()
        elif char == "h":
            match = _URL.match(text, i)
            if match and not (i and (text[i - 1].isalnum() or text[i - 1] == "_")):
                url = _trim_url(match.group())
                nodes.append(link(url, url))
                return i + len(url)
        elif char == "@":
            # "@fig:sales" without brackets, if there is such a label.
            match = _REF.match(text, i)
            if match and match.group(1) in self.labels and not (i and text[i - 1].isalnum()):
                nodes.append(ref(match.group(1)))
                return match.end()
        elif char in "*_~":
            j = i
            while j < len(text) and text[j] == char:
                j += 1
            nodes.append(_delimiter(text, i, j))
            return j
        elif char == "!":
            if text.startswith("![", i):
                brackets.append(len(nodes))
                nodes.append(_Bracket(image=True))
                return i + 2
        elif char == "[":
            match = _NOTE_REF.match(text, i)
            if match and match.group(1).casefold() in self.notes:
                nodes.append(footnote(self._note(self.notes[match.group(1).casefold()])))
                return match.end()
            match = _REFS.match(text, i)
            if match and not text.startswith("(", match.end()):
                labels = [label.strip()[1:] for label in match.group(1).split(";")]
                # Other "[@name]"s are left alone: they may be citations.
                if self.labels is not _NO_LABELS and all(
                    x in self.labels or x.startswith(_REF_PREFIXES) for x in labels
                ):
                    for n, label in enumerate(labels):
                        nodes.extend([", "] if n else [])
                        nodes.append(ref(label))
                    return match.end()
            brackets.append(len(nodes))
            nodes.append(_Bracket(image=False))
            return i + 1
        elif char == "]":
            return self._close_bracket(text, i, nodes, brackets)
        nodes.append(char)
        return i + 1

    def _close_bracket(self, text: str, i: int, nodes: list[_Node], brackets: list[int]) -> int:
        if not brackets:
            nodes.append("]")
            return i + 1
        start = brackets.pop()
        bracket = nodes[start]
        assert isinstance(bracket, _Bracket)
        found = self._target(text, i + 1, nodes[start + 1:]) if bracket.active else None
        if found is None:
            nodes[start] = "![" if bracket.image else "["
            nodes.append("]")
            return i + 1
        url, title, end = found
        content = _emphasis(nodes[start + 1:])
        if bracket.image:
            nodes[start:] = [_Image("image", _text(content), url, title=title)]
        else:
            if url.startswith("#") and (url[1:] in self.labels or url[1:].startswith(_REF_PREFIXES)) and (
                self.labels is not _NO_LABELS
            ):  # [the chart](#fig:sales)
                nodes[start:] = [ref(url[1:], _text(content).strip())]
            else:
                nodes[start:] = _link(content, url)
            for n in brackets:  # links don't nest: outer brackets are text
                node = nodes[n]
                if isinstance(node, _Bracket) and not node.image:
                    node.active = False
        return end

    def _target(self, text: str, i: int, inner: list[_Node]) -> Optional[tuple[str, str, int]]:
        """The (url, title, end) of the link whose text ended before ``i``."""
        match = _DESTINATION.match(text, i)
        if match:
            url = match.group(1) if match.group(1) is not None else match.group(2)
            title = match.group(3) or match.group(4) or ""
            return _unescape(url), _unescape(title), match.end()
        match = _LABEL.match(text, i)
        label = match.group(1) if match else ""
        if not label.strip():
            label = "".join(
                n if isinstance(n, str) else n.char * n.count if isinstance(n, _Delimiter)
                else n.text if isinstance(n, Inline) else "" for n in inner
            )
        url = self.links.get(_key(label), "")
        return (_unescape(url), "", match.end() if match else i) if url else None

    def _note(self, text: str) -> str:
        """A footnote's text: plain, with its links spelled out."""
        notes, self.notes = self.notes, {}  # notes can't refer to notes
        labels, self.labels = self.labels, _NO_LABELS  # ... or anything else
        try:
            parts = self.parse(text)
        finally:
            self.notes, self.labels = notes, labels
        return _text(map_spans(parts, lambda s: (
            [s.text if s.text == s.href else f"{s.text} ({s.href})"] if s.style == "link" else [s]
        )))


def _delimiter(text: str, i: int, j: int) -> _Node:
    """The run of ``*``, ``_`` or ``~`` at ``text[i:j]``, by CommonMark's
    rules for what can open and close emphasis."""
    char = text[i]
    before = text[i - 1] if i else " "
    after = text[j] if j < len(text) else " "
    left = not after.isspace() and (not _punctuation(after) or before.isspace() or _punctuation(before))
    right = not before.isspace() and (not _punctuation(before) or after.isspace() or _punctuation(after))
    if char == "~" and j - i != 2:
        return text[i:j]
    if char == "_":  # not inside words: snake_case_names
        return _Delimiter(char, j - i, left and (not right or _punctuation(before)),
                          right and (not left or _punctuation(after)))
    return _Delimiter(char, j - i, left, right)


def _punctuation(char: str) -> bool:
    return unicodedata.category(char)[0] in "PS"


def _emphasis(nodes: list[_Node]) -> list[InlineContent]:
    """Pair up emphasis delimiters into spans (CommonMark's algorithm)."""
    nodes = list(nodes)
    searched: dict[tuple[str, bool, int], int] = {}  # no opener for this kind of closer below here
    i = 0
    while i < len(nodes):
        closer = nodes[i]
        if not (isinstance(closer, _Delimiter) and closer.closes):
            i += 1
            continue
        key = (closer.char, closer.opens, closer.size % 3)
        bottom = searched.get(key, 0)
        for j in range(i - 1, bottom - 1, -1):
            opener = nodes[j]
            if (
                isinstance(opener, _Delimiter) and opener.opens and opener.char == closer.char
                and not (
                    (opener.closes or closer.opens) and (opener.size + closer.size) % 3 == 0
                    and (opener.size % 3 or closer.size % 3)
                )
            ):
                break
        else:
            searched[key] = i
            i += 1
            continue
        double = opener.count >= 2 and closer.count >= 2
        span = _STYLES[closer.char][double](_flatten(nodes[j + 1:i]))
        nodes[j + 1:i] = [span]
        i = j + 2
        for delimiter in (opener, closer):
            delimiter.count -= 2 if double else 1
        if not closer.count:
            del nodes[i]
        if not opener.count:
            del nodes[j]
            i -= 1
        searched = {k: min(v, j) for k, v in searched.items()}
    return _flatten(nodes)


def _flatten(nodes: list[_Node]) -> list[InlineContent]:
    """Nodes as inline content: leftover syntax becomes text again."""
    out: list[InlineContent] = []
    for node in nodes:
        if isinstance(node, _Delimiter):
            node = node.char * node.count
        elif isinstance(node, _Bracket):
            node = "![" if node.image else "["
        if isinstance(node, str) and out and isinstance(out[-1], str):
            out[-1] += node
        else:
            out.append(node)
    return out


def _link(content: list[InlineContent], url: str) -> list[_Node]:
    """A link, or just its text when the address isn't one to follow in a
    report: unsafe (``javascript:``) or an anchor in the Markdown source."""
    # Links can't contain links or notes: unwrap the first, move the second out.
    notes = [s for s in iter_spans(content) if s.style == "footnote"]
    content = map_spans(content, lambda s: (
        [] if s.style == "footnote" else list(s.content) if s.style == "link" else [s]
    ))
    scheme = _SCHEME.match(url)
    has_ref = any(s.style == "ref" for s in iter_spans(content))  # already a link
    if not url or url.startswith("#") or has_ref or (scheme and scheme.group(1).lower() not in _SAFE_SCHEMES):
        return [*content, *notes]
    return [link(content or [url], url), *notes]


@dataclass(frozen=True)
class _Image(Inline):
    """Stands in for an image until its paragraph is built, since reports
    have images as elements but not inside text."""

    title: str = ""


def _text(parts: list[InlineContent]) -> str:
    """Plain text, keeping math as TeX and leaving out footnotes."""
    return "".join(
        p if isinstance(p, str) else _text(list(p.children)) if p.children
        else "" if p.style == "footnote" else p.text
        for p in parts
    )


def _unescape(text: str) -> str:
    return unescape(_ESCAPE.sub(r"\1", text))


def _trim_url(url: str) -> str:
    """Leave out punctuation that ends the sentence rather than the URL."""
    while url:
        if url[-1] in "?!.,:;*_~'\"]" or (url[-1] == ")" and url.count(")") > url.count("(")):
            url = url[:-1]
        else:
            break
    return url


# -- building elements -------------------------------------------------------


class _Builder:
    def __init__(self, parser: _Parser) -> None:
        self.inline = _Inliner(parser)

    def text(self, source: str) -> list[InlineContent]:
        """Inline content, with images as links (or their description)."""

        def image(span: Inline) -> list[InlineContent]:
            if span.style != "image":
                return [span]
            shown = span.text or span.href
            return _flatten(_link([shown], span.href)) if _SCHEME.match(span.href) else [shown]

        parts = self.inline.parse(source)
        if not any(s.style == "image" for s in iter_spans(parts)):
            return parts

        def linked(span: Inline) -> list[InlineContent]:
            if span.style == "link":  # a picture that is a link: link its description
                inner = map_spans(span.children, lambda s: [s.text or s.href] if s.style == "image" else [s])
                return [link(inner or span.text, span.href)]
            return [span]

        # Pictures inside links first, so that links never end up nested.
        parts = [linked(p)[0] if isinstance(p, Inline) and p.style == "link" else p for p in parts]
        return map_spans(parts, image)

    def paragraph(self, source: str) -> Element:
        parts = [p for p in self.inline.parse(source) if not (isinstance(p, str) and not p.strip())]
        if len(parts) == 1 and isinstance(parts[0], _Image):
            image = parts[0]
            scheme = _SCHEME.match(image.href)
            if image.href and not (scheme and scheme.group(1).lower() in ("javascript", "vbscript")):
                return Image(image.href, image.text, image.title)
        return Paragraph(self.text(source))

    def plain(self, source: str) -> str:
        """Captions are plain text."""
        return " ".join(plain_text(self.text(source)).split())

    def figure(self, block: _Block) -> Element:
        """An image with attributes: a numbered figure. Its caption is the
        title if it has one, else the description."""
        image = self.paragraph(block.text)
        if not isinstance(image, Image):
            return Paragraph(self.text(block.children[0]))
        caption = image.title or image.alt
        if _REMOTE.match(image.src):
            if block.label:
                raise ValueError(f"Image {image.src!r} can't have the label {block.label!r}: only local images are numbered")
            return image
        width = block.options.get("width", "")
        percent = re.fullmatch(r"(\d+(?:\.\d+)?)%", width)
        if width and not (percent and 0 < float(percent.group(1)) <= 100):
            raise ValueError(f"width of image {image.src!r} must be a percentage up to 100%, got {width!r}")
        return Figure(image.src, caption, image.alt, block.label, float(percent.group(1)) / 100 if percent else None)

    def fill(self, target: Container, blocks: list[_Block]) -> None:
        """Add blocks to a container, nesting sections by heading level."""
        open_sections: list[tuple[int, Container]] = [(0, target)]
        for block in blocks:
            if block.kind == "heading" and not isinstance(target, Callout):
                while len(open_sections) > 1 and open_sections[-1][0] >= block.level:
                    open_sections.pop()
                section = open_sections[-1][1].section(
                    self.text(block.text), label=block.label, landscape=".landscape" in block.options
                )
                open_sections.append((block.level, section))
                continue
            if block.kind == "heading":
                target.heading(self.text(block.text))  # callouts can't hold sections
                continue
            for element in self.elements(block):
                open_sections[-1][1].add(element)

    def elements(self, block: _Block) -> list[Element]:
        """The elements for one block (headings: only those in a quote, where
        they can't be sections)."""
        kind = block.kind
        if kind == "paragraph":
            return [self.paragraph(block.text)]
        if kind == "figure":
            return [self.figure(block)]
        if kind == "heading":
            return [Paragraph(bold(self.text(block.text)))]
        if kind == "code":
            return [CodeBlock(block.text, block.align[0] if block.align else "")]
        if kind == "math":
            tex = _TAG.sub("", block.text.strip())
            return [Equation(tex, block.label)] if tex.strip() else []
        if kind == "rule":
            return [HorizontalRule()]
        if kind == "page break":
            return [PageBreak()]
        if kind == "table":
            rows = [[self.text(cell) for cell in row] for row in block.children]
            return [Table(rows[0], rows[1:], self.plain(block.caption), block.align, block.label,
                          striped=".striped" in block.options)]
        if kind == "alert":
            callout = Callout(block.text)
            self.fill(callout, block.children)
            return [callout]
        if kind == "quote":
            out: list[Element] = []
            for child in block.children:
                for element in self.elements(child):
                    out.append(Quote(element.parts) if isinstance(element, Paragraph) else element)
            return out
        assert kind == "list"
        return self._list(block)

    def _list(self, block: _Block) -> list[Element]:
        tasks = self._tasks(block)
        if tasks is not None:
            return [TaskList(tasks)]
        out: list[Element] = []
        items: list[Any] = []
        start = block.level
        for n, item in enumerate(block.children):
            content, others = self._item(item)
            items.extend(content)
            if others:
                # A list holds only text and lists: anything else goes after
                # its item, and the list carries on from the next number.
                out.append(ListElement(items, block.ordered, start))
                out.extend(others)
                items, start = [], block.level + n + 1
        if items:
            out.append(ListElement(items, block.ordered, start))
        return out

    def _tasks(self, block: _Block) -> Optional[list[tuple[bool, list[InlineContent]]]]:
        """``(done, text)`` pairs, if every item is a simple task."""
        tasks = []
        for item in block.children:
            match = _TASK.fullmatch(item[0].text) if len(item) == 1 and item[0].kind == "paragraph" else None
            if match is None:
                return None
            tasks.append((match.group(1) != " ", self.text(match.group(2))))
        return tasks

    def _item(self, blocks: list[_Block]) -> tuple[list[Any], list[Element]]:
        """A list item as entries for a ListElement (its text, then nested
        lists), and the elements that can't be in one."""
        text: list[InlineContent] = []
        nested: list[ListElement] = []
        others: list[Element] = []
        for block in blocks:
            if block.kind in ("paragraph", "heading") and not nested and not others:
                parts = self.text(block.text)
                if text:
                    text.append(LINE_BREAK)
                text.extend([bold(parts)] if block.kind == "heading" else parts)
            elif block.kind == "list" and not others:
                items: list[Any] = []
                for child in block.children:
                    content, more = self._item(child)
                    items.extend(content)
                    others.extend(more)
                nested.append(ListElement(items, block.ordered, block.level))
            else:
                others.extend(self.elements(block))
        return [text or [""], *nested], others


def add_markdown(target: Container, text: str, math: bool = True, skip_title: bool = False) -> None:
    """Parse Markdown and add it to a report, section or callout.

    Simplified where reports have no matching element: quotes and list items
    hold text, so a code block or table inside one follows it (a numbered list
    carries on counting); HTML other than ``<br>``, ``<sub>`` and ``<sup>``
    stays as text; links to anchors (``#...``) and with unsafe schemes keep
    only their text.

    Attributes caption, label and set up elements as in Pandoc: ``{#fig:x}``
    after an image makes it a numbered :class:`Figure` (``width=60%`` also
    works), ``Table: ... {#tbl:x}`` below a table captions it, ``{#eq:x}``
    after ``$$...$$`` and ``{#sec:x}`` after a heading label those, and
    ``[@fig:x]`` refers to any of them. ``{.landscape}`` after a heading puts
    the section on landscape pages.
    """
    if not isinstance(text, str):
        raise TypeError(f"markdown() needs a string, got {type(text).__name__}")
    parser, blocks = _parse(text, math)
    _Builder(parser).fill(target, blocks[1:] if skip_title else blocks)


def document_title(text: str, math: bool = True) -> str:
    """The title of a Markdown document: its first block, if that is the only
    level-1 heading, as plain text; else ``""``. ``add_markdown(...,
    skip_title=True)`` leaves that heading out."""
    parser, blocks = _parse(text, math)
    top = [b for b in blocks if b.kind == "heading" and b.level == 1]
    if len(top) != 1 or top[0] is not blocks[0]:
        return ""
    return plain_text(_Builder(parser).text(top[0].text)).strip()


def _parse(text: str, math: bool) -> tuple[_Parser, list[_Block]]:
    parser = _Parser(math)
    lines = [_expand_tabs(line) for line in re.split(r"\r\n|\n|\r", text)]
    return parser, parser.parse(lines)


def _expand_tabs(line: str) -> str:
    """Leading tabs as spaces, since indentation is counted in spaces."""
    stripped = line.lstrip(" \t")
    return line[:len(line) - len(stripped)].expandtabs(4) + stripped
