"""Page setup, and running headers and footers, shared by the renderers.

:class:`Page` is the paper size, orientation and margins.

A header or footer is a string (centred) or a ``(left, centre, right)``
tuple of strings. Templates may contain ``{page}``, ``{pages}``,
``{title}``, ``{subtitle}``, ``{author}`` and ``{date}``; write ``{{`` and
``}}`` for literal braces.
"""

from __future__ import annotations

import string
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional, Sequence, Union

if TYPE_CHECKING:
    from .report import Report

#: Placeholders filled per page by each renderer.
PAGE_FIELDS = ("page", "pages")
#: Placeholders filled from the report's metadata.
REPORT_FIELDS = ("title", "subtitle", "author", "date")

#: Named paper sizes: portrait (width, height) in millimetres.
PAGE_SIZES = {
    "a3": (297.0, 420.0),
    "a4": (210.0, 297.0),
    "a5": (148.0, 210.0),
    "letter": (215.9, 279.4),
    "legal": (215.9, 355.6),
    "tabloid": (279.4, 431.8),
}
ORIENTATIONS = ("portrait", "landscape")
_MIN_TEXT = 40  # mm of width and height that must be left for content

Margins = tuple[float, float, float, float]  # top, right, bottom, left


@dataclass(frozen=True)
class Page:
    """Paper size, orientation and margins, for PDF, Word, LaTeX and printed
    HTML (Markdown has no pages).

    ``size`` is ``"a3"``, ``"a4"`` (default), ``"a5"``, ``"letter"``,
    ``"legal"``, ``"tabloid"``, or a ``(width, height)`` pair in millimetres.
    ``orientation`` is ``"portrait"`` or ``"landscape"``; left out, named
    sizes are portrait and a ``(width, height)`` pair is used as it is.

    ``margins`` are in millimetres, in CSS order: one number for all sides, a
    ``(vertical, horizontal)`` pair, or ``(top, right, bottom, left)``.
    ``None`` keeps each format's default (between 18 and 25 mm).
    """

    size: Union[str, tuple[float, float]] = "a4"
    orientation: Optional[str] = None
    margins: Union[None, float, Sequence[float]] = None

    def __post_init__(self) -> None:
        if isinstance(self.size, str):
            size: Union[str, tuple[float, float]] = self.size.lower()
            if size not in PAGE_SIZES:
                raise ValueError(
                    f"Unknown page size {self.size!r}: use one of {', '.join(map(repr, PAGE_SIZES))} "
                    "or (width, height) in millimetres"
                )
        else:
            numbers = _millimetres(self.size, "size")
            if len(numbers) != 2:
                raise ValueError("A page size must be a name or (width, height) in millimetres")
            size = (numbers[0], numbers[1])
        if self.orientation is not None and self.orientation not in ORIENTATIONS:
            raise ValueError(f"orientation must be 'portrait' or 'landscape', got {self.orientation!r}")
        object.__setattr__(self, "size", size)
        if self.margins is not None:
            m = _millimetres(self.margins, "margins")
            if len(m) not in (1, 2, 4):
                raise ValueError("margins must be one number, (vertical, horizontal) or (top, right, bottom, left)")
            box = {1: m * 4, 2: m * 2, 4: m}[len(m)]
            object.__setattr__(self, "margins", tuple(box))
        top, right, bottom, left = self.box(0)
        if self.width - left - right < _MIN_TEXT or self.height - top - bottom < _MIN_TEXT:
            raise ValueError(
                f"The margins leave no room for content: a {self.width:g} x {self.height:g} mm page "
                f"needs at least {_MIN_TEXT} mm between them"
            )

    @property
    def dimensions(self) -> tuple[float, float]:
        """``(width, height)`` in millimetres, with the orientation applied."""
        w, h = PAGE_SIZES[self.size] if isinstance(self.size, str) else self.size
        if self.orientation == "landscape":
            return max(w, h), min(w, h)
        if self.orientation == "portrait":
            return min(w, h), max(w, h)
        return w, h

    @property
    def width(self) -> float:
        return self.dimensions[0]

    @property
    def height(self) -> float:
        return self.dimensions[1]

    @property
    def is_portrait(self) -> bool:
        return self.width < self.height

    @property
    def turned(self) -> "Page":
        """This page turned sideways, with the same margins on each side."""
        return Page((self.height, self.width), margins=self.margins)

    @property
    def is_default_size(self) -> bool:
        """Whether this is portrait A4, which every format uses by default."""
        return self.dimensions == PAGE_SIZES["a4"]

    def box(self, vertical: float, horizontal: Optional[float] = None) -> Margins:
        """``(top, right, bottom, left)`` margins in millimetres, or the
        given format defaults when none were set."""
        if self.margins is None:
            side = vertical if horizontal is None else horizontal
            return vertical, side, vertical, side
        top, right, bottom, left = self.margins  # type: ignore[misc]  # normalized above
        return top, right, bottom, left


def _millimetres(value: Union[float, Sequence[float]], what: str) -> list[float]:
    values = [value] if isinstance(value, (int, float)) else list(value)
    for v in values:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise TypeError(f"Page {what} must be numbers (millimetres), got {v!r}")
        if not 0 <= v < 5000:
            raise ValueError(f"Page {what} must be between 0 and 5000 mm, got {v!r}")
    return [float(v) for v in values]


def make_page(value: Union[None, str, Page]) -> Page:
    """Normalize the ``page`` argument of a report."""
    if value is None:
        return Page()
    if isinstance(value, str):
        return Page(value)
    if isinstance(value, Page):
        return value
    raise TypeError(f"page must be a Page, a size name or None, got {type(value).__name__}")


Band = tuple[str, str, str]  # left, centre, right
#: A segment of a filled template: ("text", literal) / ("page", "") / ("pages", "").
Segment = tuple[str, str]


def parse_band(value: Union[None, str, Sequence[str]], what: str) -> Optional[Band]:
    """Normalize a header/footer argument to ``(left, centre, right)``."""
    if value is None:
        return None
    if isinstance(value, str):
        band: Band = ("", value, "")
    else:
        parts = list(value)
        if len(parts) != 3 or not all(isinstance(p, str) for p in parts):
            raise ValueError(f"{what} must be a string or a (left, centre, right) tuple of strings")
        band = (parts[0], parts[1], parts[2])
    for text in band:
        _fields(text, what)  # validate early
    return band if any(band) else None


def _fields(text: str, what: str) -> list[tuple[str, Optional[str]]]:
    try:
        parsed = list(string.Formatter().parse(text))
    except ValueError as exc:
        raise ValueError(f"Invalid {what} template {text!r}: {exc}") from None
    for _, field, spec, conversion in parsed:
        if field is None:
            continue
        if field not in PAGE_FIELDS + REPORT_FIELDS:
            known = ", ".join("{" + f + "}" for f in PAGE_FIELDS + REPORT_FIELDS)
            raise ValueError(f"Unknown placeholder {{{field}}} in {what}; use {known}")
        if spec or conversion:
            raise ValueError(f"Placeholders in {what} can't have a format or conversion: {text!r}")
    return [(literal, field) for literal, field, _, _ in parsed]


def segments(text: str, report: "Report") -> list[Segment]:
    """Split a template into literal text (report fields filled in) and
    ``page`` / ``pages`` markers for the renderer to fill."""
    out: list[Segment] = []

    def add_text(value: str) -> None:
        if not value:
            return
        if out and out[-1][0] == "text":
            out[-1] = ("text", out[-1][1] + value)
        else:
            out.append(("text", value))

    for literal, field in _fields(text, "template"):
        add_text(literal)
        if field in PAGE_FIELDS:
            out.append((field, ""))
        elif field is not None:
            add_text(str(getattr(report, field)))
    return out
