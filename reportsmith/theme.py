"""One look for every format: accent and heading colours, and fonts.

A :class:`Theme` is given to the report (``Report(theme=Theme(...))``) and
applied by the HTML, LaTeX, PDF and Word renderers. Markdown has no colours or
fonts, so it is unaffected.
"""

from __future__ import annotations

import os
import re
import struct
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterator, Optional, Union

from .colors import check_color

# Font names end up in CSS, LaTeX and XML, so only allow what names need.
_FONT_NAME = re.compile(r"[^\W_](?:[^\W_]|[ .+'-])*")

#: (regular, bold, italic, bold-italic) font files.
FontFiles = tuple[str, str, str, str]
_STYLES = ("regular", "bold", "italic", "bold italic")


@dataclass(frozen=True)
class Theme:
    """Colours and fonts shared by every format.

    ``accent`` colours links and the cover's rule; ``heading_color`` the
    title and headings. Both are a hex value (``"#0f766e"``) or one of the
    names used for table cells (``"red"``, ``"green"``, ``"amber"``,
    ``"blue"``, ``"gray"``). In HTML's dark mode they are lightened where
    needed to stay readable.

    ``font`` and ``mono_font`` are font family names (``"Georgia"``), for
    text and for code. HTML and Word files name the font, so it has to be
    installed where they are read; PDF embeds it, so it has to be installed
    where the report is made (or pass font files to ``to_pdf()``); LaTeX uses
    it with XeLaTeX and LuaLaTeX.

    Anything left as ``None`` keeps the format's default.
    """

    accent: Optional[str] = None
    heading_color: Optional[str] = None
    font: Optional[str] = None
    mono_font: Optional[str] = None

    def __post_init__(self) -> None:
        for name in ("accent", "heading_color"):
            object.__setattr__(self, name, check_color(getattr(self, name), name))
        for name in ("font", "mono_font"):
            value = getattr(self, name)
            if value is None:
                continue
            if not isinstance(value, str):
                raise TypeError(f"{name} must be a font family name, got {type(value).__name__}")
            if not _FONT_NAME.fullmatch(value.strip()):
                raise ValueError(f"Invalid {name} {value!r}: use one font family name, like 'Georgia'")
            object.__setattr__(self, name, value.strip())


def make_theme(value: Optional[Theme]) -> Theme:
    """Normalize the ``theme`` argument of a report."""
    if value is None:
        return Theme()
    if isinstance(value, Theme):
        return value
    raise TypeError(
        f"theme must be a Theme or None, got {type(value).__name__} "
        "(HTML's 'light' / 'dark' setting is to_html(theme=...))"
    )


# -- finding installed fonts, for PDF ----------------------------------------


def _font_dirs() -> list[Path]:
    home = Path.home()
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        return [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts", local / "Microsoft" / "Windows" / "Fonts"]
    if sys.platform == "darwin":
        return [Path("/System/Library/Fonts"), Path("/Library/Fonts"), home / "Library" / "Fonts"]
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), data / "fonts", home / ".fonts"]


def _font_names(path: Union[str, Path]) -> Optional[tuple[str, str]]:
    """The ``(family, style)`` a TrueType file declares in its name table."""
    try:
        with open(path, "rb") as f:
            version, tables = struct.unpack(">4sH6x", f.read(12))
            if version not in (b"\x00\x01\x00\x00", b"true"):
                return None  # not TrueType outlines (or a collection)
            for _ in range(tables):
                tag, _, offset, length = struct.unpack(">4sIII", f.read(16))
                if tag == b"name":
                    f.seek(offset)
                    data = f.read(length)
                    break
            else:
                return None
        count, strings = struct.unpack(">2xHH", data[:6])
        names: dict[int, str] = {}
        for i in range(count):
            platform, _, language, name_id, size, start = struct.unpack(">6H", data[6 + 12 * i:18 + 12 * i])
            if name_id not in (1, 2):
                continue
            raw = data[strings + start:strings + start + size]
            if platform == 3 and language == 0x409:  # Windows, US English: preferred
                names[name_id] = raw.decode("utf-16-be", "replace")
            elif platform in (0, 3):
                names.setdefault(name_id, raw.decode("utf-16-be", "replace"))
            elif platform == 1 and language == 0:
                names.setdefault(name_id, raw.decode("mac-roman", "replace"))
        return (names[1], names.get(2, "Regular")) if 1 in names else None
    except (OSError, struct.error):
        return None


def _font_files() -> Iterator[Path]:
    for folder in _font_dirs():
        for root, dirs, files in os.walk(folder):
            dirs.sort()
            for name in sorted(files):
                if name.lower().endswith(".ttf"):
                    yield Path(root) / name


@lru_cache(maxsize=None)
def find_font(family: str) -> Optional[FontFiles]:
    """The installed TrueType files of a font family, or ``None``.

    Styles the family doesn't have are filled in with the closest one.
    """
    wanted = family.casefold()
    found: dict[str, str] = {}
    for path in _font_files():
        names = _font_names(path)
        if names is None or names[0].casefold() != wanted:
            continue
        style = names[1].casefold().replace("oblique", "italic")
        found.setdefault({"normal": "regular", "book": "regular"}.get(style, style), str(path))
        if all(s in found for s in _STYLES):
            break
    regular = found.get("regular")
    if regular is None:
        return None
    bold = found.get("bold", regular)
    italic = found.get("italic", regular)
    return regular, bold, italic, found.get("bold italic", found.get("bold", italic))
