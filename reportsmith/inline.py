"""Inline (span-level) content: bold, italic, code, links, strikethrough,
subscript, superscript, math and footnotes.

Block elements accept either a plain string or a list mixing strings and
:class:`Inline` objects, so the same content renders correctly in every
format. Styles nest: ``bold(link("docs", "https://..."))``,
``italic(["see ", bold("this")])``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Iterable, Iterator, Sequence, Union

InlineContent = Union[str, "Inline"]
# What users may pass wherever inline text is expected.
TextLike = Union[str, "Inline", Sequence[InlineContent]]


@dataclass(frozen=True)
class Inline:
    """A span of text with a style: 'bold', 'italic', 'code', 'link',
    'strike', 'sub', 'sup', 'math' (whose text is TeX), 'footnote' (whose
    text is the note itself), 'ref' (whose href is the label it refers to) or
    'break' (a line break).

    ``children`` holds the content of a span with other spans inside it, and
    is empty for plain text; ``text`` is always the span's plain text."""

    style: str
    text: str
    href: str = ""
    children: tuple[InlineContent, ...] = ()

    @property
    def content(self) -> tuple[InlineContent, ...]:
        """What the span contains: its ``children``, or else its text."""
        return self.children or (self.text,)


#: A line break inside a paragraph (Markdown's hard line break).
LINE_BREAK = Inline("break", "\n")


def _span(style: str, content: TextLike, href: str = "") -> Inline:
    parts = normalize(content)
    if style in ("bold", "italic", "strike"):
        # Bold inside bold is just bold; repeating it would toggle it off in
        # formats with paired markers.
        parts = map_spans(parts, lambda s: list(s.content) if s.style == style else [s])
    if not any(isinstance(p, Inline) for p in parts):
        return Inline(style, "".join(str(p) for p in parts), href)
    text = "".join(
        p if isinstance(p, str) else p.text
        for p in parts
        if not (isinstance(p, Inline) and p.style == "footnote")
    )
    return Inline(style, text, href, tuple(parts))


def iter_spans(parts: Iterable[InlineContent]) -> Iterator[Inline]:
    """Every span in inline content, including nested ones."""
    for part in parts:
        if isinstance(part, Inline):
            yield part
            yield from iter_spans(part.children)


def has_span(parts: Iterable[InlineContent], *styles: str) -> bool:
    """Whether inline content has a span of any of these styles, at any depth."""
    return any(span.style in styles for span in iter_spans(parts))


def map_spans(
    parts: Iterable[InlineContent], change: Callable[[Inline], list[InlineContent]]
) -> list[InlineContent]:
    """Copy inline content, replacing each span by ``change(span)`` (a list,
    so a span can be dropped or unwrapped). Nested spans are changed first."""
    out: list[InlineContent] = []
    for part in parts:
        if not isinstance(part, Inline):
            out.append(part)
            continue
        if part.children:
            children = map_spans(part.children, change)
            if any(isinstance(c, Inline) for c in children):
                part = replace(part, children=tuple(children))
            else:  # nothing nested is left: back to plain text
                part = replace(part, text="".join(map(str, children)), children=())
        out.extend(change(part))
    return out


def without_spans(parts: Iterable[InlineContent], *styles: str) -> list[InlineContent]:
    """Inline content with every span of these styles removed."""
    return map_spans(parts, lambda s: [] if s.style in styles else [s])


def bold(text: TextLike) -> Inline:
    """Bold text span. Like the other text styles, it takes a string,
    another span, or a list mixing the two."""
    return _span("bold", text)


def italic(text: TextLike) -> Inline:
    """Italic text span."""
    return _span("italic", text)


def code(text: str) -> Inline:
    """Inline code span."""
    return Inline("code", text)


def link(text: TextLike, href: str) -> Inline:
    """Hyperlink span. Its text can be styled, but can't contain anything
    that is itself a link: links, ``ref()`` or ``footnote()``."""
    span = _span("link", text, href)
    if has_span(span.children, "link", "ref", "footnote"):
        raise ValueError("A link can't contain another link, ref() or footnote()")
    return span


def strike(text: TextLike) -> Inline:
    """Strikethrough text span."""
    return _span("strike", text)


def sub(text: TextLike) -> Inline:
    """Subscript text span, e.g. the 2 in H2O."""
    return _span("sub", text)


def sup(text: TextLike) -> Inline:
    """Superscript text span, e.g. the 2 in m2."""
    return _span("sup", text)


def math(tex: str) -> Inline:
    """Inline math written in TeX, e.g. ``math(r"E = mc^2")``.

    Typeset in LaTeX, Markdown (``$...$``) and HTML (MathJax); approximated
    in Unicode in PDF ("E = mc²").
    """
    if not tex.strip():
        raise ValueError("math() needs some TeX")
    return Inline("math", tex.strip())


def footnote(text: str) -> Inline:
    """A footnote: renders as a numbered marker where it is placed, with
    ``text`` shown as the note (numbered in document order)."""
    return Inline("footnote", text)


def ref(label: str, text: str = "") -> Inline:
    """A cross-reference to the section, figure, table or equation with this
    ``label``.

    Renders as "Figure 2" / "Table 1" / "Equation 3" (linked where the
    format allows), or as ``text`` if given.
    """
    return Inline("ref", text, label)


def normalize(content: TextLike) -> list[InlineContent]:
    """Coerce any accepted text input into a flat list of str/Inline parts."""
    if isinstance(content, (str, Inline)):
        return [content]
    if isinstance(content, Iterable):
        parts: list[InlineContent] = []
        for item in content:
            if isinstance(item, (str, Inline)):
                parts.append(item)
            else:
                parts.append(str(item))
        return parts
    return [str(content)]
