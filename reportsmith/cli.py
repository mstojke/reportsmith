"""The ``reportsmith`` command: turns a Markdown file into a report.

    reportsmith build report.md -o report.pdf

Settings come from the command line or from a front matter block at the top
of the file; the command line wins.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import warnings
from pathlib import Path
from typing import Any, Optional, Sequence
from urllib.parse import unquote

from .elements import Figure, Image
from .numbering import iter_elements
from .page import PAGE_SIZES, Page
from .reader import add_markdown, document_title
from .report import _SAVERS, Report
from .theme import Theme

_MATTER_LINE = re.compile(r"([A-Za-z][\w-]*)[ \t]*:(?:[ \t]+(.*))?")
_REMOTE = re.compile(r"[A-Za-z][A-Za-z0-9+.-]+:")  # a scheme; "C:" is a drive
_ALIASES = {"language": "lang", "numbersections": "section_numbers", "number_sections": "section_numbers"}


def _parser() -> argparse.ArgumentParser:
    from . import __version__

    parser = argparse.ArgumentParser(prog="reportsmith", description="Build reports from Markdown.")
    parser.add_argument("--version", action="version", version=f"reportsmith {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)
    build = commands.add_parser(
        "build",
        help="turn a Markdown file into PDF, HTML, Word, LaTeX or Markdown",
        description="Turn a Markdown file into a report. The format is chosen by the output file's "
                    f"extension: {', '.join(sorted(_SAVERS))}.",
        epilog="Settings can also go in a front matter block at the top of the file, between two "
               "'---' lines, e.g. 'title: Q3 Report'. Options given here take precedence.",
    )
    build.add_argument("input", help="Markdown file, or - for standard input")
    build.add_argument("-o", "--output", action="append", required=True, metavar="FILE",
                       help="file to write; repeat for several formats")

    # Options default to None, meaning "not given", so front matter can fill them in.
    info = build.add_argument_group("document")
    info.add_argument("--title", help="default: the document's only # heading, or else the file name")
    info.add_argument("--subtitle")
    info.add_argument("--author")
    info.add_argument("--date", help="shown as given; 'today' for today's date")
    info.add_argument("--lang", help="language of labels such as 'Figure' and 'Contents', e.g. pl")

    layout = build.add_argument_group("layout")
    yes_no = argparse.BooleanOptionalAction
    layout.add_argument("--toc", action=yes_no, help="add a table of contents")
    layout.add_argument("--list-of-figures", action=yes_no, help="list the numbered figures")
    layout.add_argument("--list-of-tables", action=yes_no, help="list the numbered tables")
    layout.add_argument("--section-numbers", action=yes_no, help="number the sections")
    layout.add_argument("--cover", action=yes_no, help="put the title on a cover page")
    layout.add_argument("--header", help="running header, e.g. '{title}'")
    layout.add_argument("--footer", help="running footer, e.g. 'Page {page} of {pages}'; '' for none")
    layout.add_argument("--page", metavar="SIZE", help=f"{', '.join(PAGE_SIZES)}, or WIDTHxHEIGHT in mm")
    layout.add_argument("--landscape", action=yes_no, help="turn the page on its side")
    layout.add_argument("--margins", metavar="MM",
                        help="one number, VERTICAL,HORIZONTAL or TOP,RIGHT,BOTTOM,LEFT")

    look = build.add_argument_group("appearance")
    look.add_argument("--accent", metavar="COLOR", help="colour of links, e.g. '#0f766e'")
    look.add_argument("--heading-color", metavar="COLOR")
    look.add_argument("--font", metavar="FAMILY", help="font for text")
    look.add_argument("--mono-font", metavar="FAMILY", help="font for code")
    look.add_argument("--highlight", action=yes_no, help="colour code blocks (needs Pygments)")
    look.add_argument("--html-theme", choices=("auto", "light", "dark"), help="colours of HTML output")
    build.add_argument("--math", action=yes_no, help="read $...$ as math (default: yes)")
    return parser


# -- front matter ------------------------------------------------------------


def split_front_matter(text: str) -> tuple[dict[str, Any], str]:
    """Split a document into its front matter and its Markdown.

    Reads the simple part of YAML that front matter normally uses: ``key:
    value`` lines, with quoted or plain text, numbers, true / false, and
    lists. Anything more complex is skipped.
    """
    lines = text.splitlines()
    if not lines or lines[0].rstrip() != "---":
        return {}, text
    end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() in ("---", "...")), 0)
    matter = lines[1:end]
    # A document may also start with a rule: front matter begins with a key.
    first = next((line for line in matter if line.strip() and not line.startswith("#")), "")
    if not _MATTER_LINE.fullmatch(first.rstrip()):
        return {}, text
    values: dict[str, Any] = {}
    key = ""
    for line in matter:
        match = _MATTER_LINE.fullmatch(line.rstrip())
        if match:
            key = match.group(1).lower().replace("-", "_")
            key = _ALIASES.get(key, key)
            values[key] = _value((match.group(2) or "").strip())
        elif re.match(r"\s*- ", line) and key and values[key] in (None, []) or isinstance(values.get(key), list):
            item = re.fullmatch(r"\s*- (.*)", line.rstrip())
            if item:
                values[key] = [*(values[key] or []), _value(item.group(1).strip())]
    return values, "\n".join(lines[end + 1:])


def _value(text: str) -> Any:
    if text[:1] in ('"', "[", "{"):
        try:
            return json.loads(text)
        except ValueError:
            if text.startswith("[") and text.endswith("]"):
                return [_value(part.strip()) for part in text[1:-1].split(",") if part.strip()]
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        return text[1:-1].replace("''", "'") if text[0] == "'" else text[1:-1]
    text = re.sub(r"\s+#.*", "", text)
    if text.lower() in ("true", "yes", "on"):
        return True
    if text.lower() in ("false", "no", "off"):
        return False
    return None if text in ("", "~", "null") else text


class _Settings:
    """Settings from the command line, then from front matter."""

    def __init__(self, args: argparse.Namespace, matter: dict[str, Any]):
        self.args, self.matter = args, matter

    def get(self, name: str) -> Any:
        value = getattr(self.args, name, None)
        return self.matter.get(name) if value is None else value

    def text(self, name: str) -> str:
        value = self.get(name)
        if value is None:
            return ""
        if isinstance(value, list):  # e.g. several authors
            return ", ".join(str(v) for v in value)
        return str(value)

    def flag(self, name: str, default: bool = False) -> bool:
        value = self.get(name)
        if value is None:
            return default
        if not isinstance(value, bool):
            raise ValueError(f"{name} must be true or false, got {value!r}")
        return value


# -- building ----------------------------------------------------------------


def _numbers(value: Any, what: str, separator: str = ",") -> list[float]:
    parts = value if isinstance(value, list) else str(value).split(separator)
    try:
        return [float(str(p)) for p in parts]
    except ValueError:
        raise ValueError(f"Invalid {what} {value!r}: expected numbers in millimetres") from None


def _page(settings: _Settings) -> Page:
    size: Any = settings.get("page")
    if size is None:
        size = "a4"
    elif isinstance(size, list) or re.fullmatch(r"[\d.]+\s*x\s*[\d.]+", str(size).lower()):
        size = tuple(_numbers(size if isinstance(size, list) else size.lower(), "page size", "x"))
    else:
        size = str(size)
    margins = settings.get("margins")
    if margins is not None:
        margins = _numbers(margins, "margins")
    landscape = settings.get("landscape")
    orientation = None
    if landscape is not None:
        orientation = "landscape" if settings.flag("landscape") else "portrait"
    return Page(size, orientation, margins)


def _band(value: Any, default: Any) -> Any:
    """A header or footer: text, or a list of [left, centre, right]."""
    if value is None:
        return default
    if isinstance(value, list):
        return tuple("" if v is None else str(v) for v in value)
    return str(value) if value else None  # "" or false: none


def make_report(text: str, settings: _Settings, name: str) -> Report:
    """The report for a document's Markdown. ``name`` is the title to use when
    neither the settings nor the document has one."""
    math = settings.flag("math", True)
    heading = document_title(text, math)
    title = settings.text("title") or heading or name
    date = settings.text("date")
    keywords = settings.get("keywords") or []
    numbers = settings.get("section_numbers")
    if isinstance(numbers, str):
        if not numbers.isdigit():
            raise ValueError(f"section_numbers must be true, false or a depth 1-5, got {numbers!r}")
        numbers = int(numbers)
    report = Report(
        title,
        subtitle=settings.text("subtitle"),
        author=settings.text("author"),
        date=_dt.date.today() if date.lower() == "today" else date,
        description=settings.text("description"),
        keywords=[k.strip() for k in keywords.split(",")] if isinstance(keywords, str) else keywords,
        language=settings.text("lang") or "en",
        header=_band(settings.get("header"), None),
        footer=_band(settings.get("footer"), "{page}"),
        section_numbers=numbers or False,
        cover=settings.flag("cover"),
        page=_page(settings),
        theme=Theme(*(settings.text(k) or None for k in ("accent", "heading_color", "font", "mono_font"))),
    )
    if settings.flag("toc"):
        report.toc()
    if settings.flag("list_of_figures"):
        report.list_of_figures()
    if settings.flag("list_of_tables"):
        report.list_of_tables()
    add_markdown(report, text, math=math, skip_title=heading == title)
    return report


def _place_images(images: list[tuple[Image, str]], figures: list[tuple[Figure, str]],
                  base: Path, output: Path) -> None:
    """Point images and figures, whose paths are relative to the Markdown
    file, to where this output needs them: the file itself when it is
    embedded, else a path relative to the output."""
    embedded = output.suffix.lower() in (".pdf", ".docx")
    folder = output.resolve().parent

    def place(src: str) -> str:
        path = _local(src, base)
        if embedded:
            return str(path)
        try:
            return Path(os.path.relpath(path, folder)).as_posix()
        except ValueError:  # another drive
            return path.as_posix()

    for image, src in images:
        if not embedded and folder == base:
            image.src = src
            continue
        image.src = place(src)
        if not embedded and output.suffix.lower() != ".tex":
            image.src = image.src.replace(" ", "%20")
    for figure, src in figures:
        figure.source = place(src)


def _local(src: str, base: Path) -> Path:
    path = base / src
    return path if path.exists() else base / unquote(src)  # "my%20chart.png"


def _build(args: argparse.Namespace) -> None:
    outputs = [Path(o) for o in args.output]
    for output in outputs:
        if output.suffix.lower() not in _SAVERS:
            raise ValueError(
                f"Can't tell the format of {str(output)!r} from its extension; "
                f"use one of {', '.join(sorted(_SAVERS))}"
            )
    if args.input == "-":
        data, base, name = sys.stdin.buffer.read(), Path.cwd(), "Report"
    else:
        source = Path(args.input)
        for output in outputs:
            if output.resolve() == source.resolve():
                raise ValueError(f"{str(output)!r} is the input file; choose another output")
        data, base = source.read_bytes(), source.resolve().parent
        name = re.sub(r"[-_\s]+", " ", source.stem).strip() or "Report"
        name = name[0].upper() + name[1:]
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{args.input!r} isn't UTF-8 text") from None

    matter, text = split_front_matter(text)
    settings = _Settings(args, matter)
    report = make_report(text, settings, name)
    images = [
        (el, el.src) for el in iter_elements(report) if isinstance(el, Image) and not _REMOTE.match(el.src)
    ]
    figures = [(el, str(el.source)) for el in iter_elements(report) if isinstance(el, Figure)]
    for _, src in [*images, *figures]:
        if not _local(src, base).is_file():
            warnings.warn(f"image not found: {src}", stacklevel=2)

    for output in outputs:
        options: dict[str, Any] = {}
        kind = _SAVERS[output.suffix.lower()]
        if kind != "save_markdown" and settings.flag("highlight"):
            options["highlight"] = True
        if kind == "save_html":
            options["theme"] = settings.text("html_theme") or "auto"
        _place_images(images, figures, base, output)
        output.parent.mkdir(parents=True, exist_ok=True)
        print(f"Wrote {report.save(output, **options)}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the command; returns the exit status (0, or 1 after an error).
    Wrong usage exits with status 2."""
    for stream in (sys.stdout, sys.stderr):
        # File names the console's encoding lacks must not end in an error.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = _parser().parse_args(argv)
    with warnings.catch_warnings():
        warnings.simplefilter("default", UserWarning)
        warnings.showwarning = lambda message, *_, **__: print(f"reportsmith: warning: {message}", file=sys.stderr)
        try:
            _build(args)
        except OSError as exc:
            where = f"{exc.filename}: " if exc.filename else ""
            print(f"reportsmith: error: {where}{exc.strerror or exc}", file=sys.stderr)
            return 1
        except (ImportError, RuntimeError, TypeError, ValueError) as exc:
            print(f"reportsmith: error: {exc}", file=sys.stderr)
            return 1
    return 0
