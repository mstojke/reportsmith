"""Page setup (Page) and the cross-format Theme."""

import io
import re
import zipfile

import pytest

from reportsmith import Cover, Page, Report, Theme, link
from reportsmith.renderers.html import DEFAULT_CSS, brand_css, page_css, theme_css


def part(r, name="word/document.xml"):
    return zipfile.ZipFile(io.BytesIO(r.to_docx())).read(name).decode()


def png(width, height):
    from reportsmith.renderers.docx import placeholder_png

    return placeholder_png(width, height)


class TestPage:
    def test_defaults(self):
        page = Page()
        assert page.dimensions == (210, 297) and page.is_default_size
        assert page.box(18) == (18, 18, 18, 18) and page.box(20, 18) == (20, 18, 20, 18)

    def test_sizes_and_orientation(self):
        assert Page("Letter", "landscape").dimensions == (279.4, 215.9)
        assert Page((200, 100)).dimensions == (200, 100)
        assert Page((200, 100), "portrait").dimensions == (100, 200)

    def test_margins_in_css_order(self):
        assert Page(margins=10).box(0) == (10, 10, 10, 10)
        assert Page(margins=(10, 20)).box(0) == (10, 20, 10, 20)
        assert Page(margins=[1, 2, 3, 4]).box(0) == (1, 2, 3, 4)

    @pytest.mark.parametrize("args", [
        {"size": "a9"}, {"size": (1, 2, 3)}, {"orientation": "sideways"}, {"margins": (1, 2, 3)},
        {"margins": -1}, {"margins": 100}, {"size": (30, 300)}, {"margins": float("nan")},
    ])
    def test_invalid(self, args):
        with pytest.raises(ValueError):
            Page(**args)

    def test_wrong_types(self):
        with pytest.raises(TypeError):
            Page(margins=("1cm", 2))
        with pytest.raises(TypeError, match="page must be"):
            Report("T", page=42)

    def test_report_accepts_a_size_name(self):
        r = Report("T", page="letter")
        assert r.page == Page("letter")
        r.page = None
        assert r.page == Page()

    def test_word(self):
        xml = part(Report("T", page=Page("letter", "landscape", margins=(10, 25.4)), cover=True))
        assert xml.count('<w:pgSz w:w="15840" w:h="12240" w:orient="landscape"/>') == 2
        assert 'w:top="567" w:right="1440" w:bottom="567" w:left="1440" w:header="283"' in xml

    def test_word_default_is_unchanged(self):
        xml = part(Report("T"))
        assert '<w:pgSz w:w="11906" w:h="16838"/>' in xml
        assert 'w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567"' in xml

    def test_word_picture_fits_a_landscape_page(self):
        r = Report("T", page=Page(orientation="landscape"))
        r.figure(png(100, 100), width=1)
        cx, cy = map(int, re.search(r'<wp:extent cx="(\d+)" cy="(\d+)"', part(r)).groups())
        assert cx == cy < (210 - 40) * 36000

    def test_latex(self):
        tex = Report("T", page=Page("letter", margins=15)).to_latex()
        assert "paperwidth=215.9mm, paperheight=279.4mm, top=15mm, right=15mm" in tex
        assert "\\geometry{" not in Report("T").to_latex()

    def test_html(self):
        css = page_css(Report("T", page=Page("a5", "landscape", margins=(10, 12)), footer=None))
        assert "size: 210mm 148mm;" in css and "margin: 10mm 12mm 10mm 12mm;" in css
        assert "size:" not in page_css(Report("T"))


class TestPagePdf:
    @pytest.fixture(autouse=True)
    def _needs(self):
        pytest.importorskip("fpdf")
        self.pypdf = pytest.importorskip("pypdf")

    def read(self, r):
        return self.pypdf.PdfReader(io.BytesIO(r.to_pdf()))

    def test_page_size(self):
        box = self.read(Report("T", page=Page("letter", "landscape"))).pages[0].mediabox
        assert (round(box.width), round(box.height)) == (792, 612)

    def test_full_width_figure_fits_a_landscape_page(self):
        r = Report("T", page=Page(orientation="landscape"))
        r.page_break()
        r.figure(png(100, 100), caption="Square")
        assert len(self.read(r).pages) == 2

    def test_tiny_page_with_headings(self):
        r = Report("T", page=Page((60, 60), margins=5), header="{title}")
        r.toc()
        for n in range(3):
            r.section(f"S{n}").paragraph("text")
        text = "".join(p.extract_text() for p in self.read(r).pages)
        assert "S2" in text


class TestTheme:
    def test_validation(self):
        assert Theme(accent="#ABC").accent == "#aabbcc" and Theme(accent="grey").accent == "gray"
        for bad in ({"accent": "teal"}, {"font": "A, B"}, {"font": ""}, {"mono_font": "x}\\input{y"}):
            with pytest.raises(ValueError):
                Theme(**bad)
        with pytest.raises(TypeError):
            Theme(font=("a.ttf",))
        with pytest.raises(TypeError, match="to_html"):
            Report("T", theme="dark")

    def test_no_theme_changes_nothing(self):
        assert theme_css("auto", Theme()) == DEFAULT_CSS
        assert "rsaccent" not in Report("T").to_latex()

    def test_html(self):
        r = Report("T", theme=Theme(accent="#0f766e", heading_color="#7c2d12", font="Georgia", mono_font="Fira Code"))
        out = r.to_html()
        assert "--accent: #0f766e; --heading: #7c2d12;" in out
        assert 'body { font-family: "Georgia", -apple-system' in out
        assert 'code, pre { font-family: "Fira Code", monospace; }' in out
        assert '9pt "Georgia"' in page_css(r)

    def test_dark_mode_lightens_dark_colours(self):
        r = Report("T", theme=Theme(accent="#000080"))
        accents = re.findall(r"--accent: (#\w+)", brand_css(r.theme, "dark"))
        assert accents[0] != "#000080" and accents[1] == "#000080"  # screen, then print
        assert re.findall(r"--accent: (#\w+)", brand_css(r.theme, "light")) == ["#000080"]

    def test_custom_css_replaces_the_theme(self):
        r = Report("T", theme=Theme(accent="#0f766e"))
        assert "#0f766e" not in r.to_html(css="p {}")
        assert "#0f766e" in r.to_html(css=theme_css("light", r.theme))

    def test_word(self):
        r = Report("T", theme=Theme(accent="#0f766e", heading_color="#7c2d12", font="Georgia", mono_font="Courier New"))
        styles = part(r, "word/styles.xml")
        assert '<w:rFonts w:ascii="Georgia"' in styles and 'w:ascii="Courier New"' in styles
        assert '<w:color w:val="0F766E"/><w:u' in styles
        assert styles.count('w:val="7C2D12"') == 7  # Title and six headings

    def test_latex(self):
        tex = Report("T", subtitle="S", cover=Cover(), theme=Theme("#0f766e", "#7c2d12", "Georgia")).to_latex()
        assert "\\definecolor{rsaccent}{HTML}{0F766E}" in tex
        assert "{\\color{rsaccent}\\rule" in tex
        assert "\\title{\\textcolor{rsheading}{T}\\\\[0.3em]\\large S}" in tex
        assert "\\IfFontExistsTF{Georgia}{\\setmainfont{Georgia}}{}" in tex

    def test_markdown_is_unaffected(self):
        assert Report("T", date="", theme=Theme("red")).to_markdown() == Report("T", date="").to_markdown()


class TestThemePdf:
    @pytest.fixture(autouse=True)
    def _needs(self):
        pytest.importorskip("fpdf")

    def test_missing_font_warns_and_falls_back(self):
        r = Report("T", theme=Theme(font="No Such Font"))
        with pytest.warns(UserWarning, match="No Such Font"):
            assert r.to_pdf().startswith(b"%PDF")

    def test_installed_font_is_embedded(self):
        from reportsmith.theme import _font_files, _font_names, find_font

        names = next((n for n in map(_font_names, _font_files()) if n and n[1] == "Regular" and find_font(n[0])), None)
        if names is None:
            pytest.skip("no TrueType fonts installed")
        files = find_font(names[0])
        assert len(files) == 4
        r = Report("T", theme=Theme("#0f766e", font=None))
        r.paragraph(link("x", "https://e.org"))
        assert r.to_pdf(fonts=files).startswith(b"%PDF")

    def test_not_a_font(self, tmp_path):
        from reportsmith.theme import _font_names

        bad = tmp_path / "x.ttf"
        for data in (b"", b"hello world, not a font", b"\x00\x01\x00\x00\x00\x09" + b"\x00" * 6):
            bad.write_bytes(data)
            assert _font_names(bad) is None
