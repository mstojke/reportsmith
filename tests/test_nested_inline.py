"""Nested inline styles: bold links, bold italic, styled link text, ..."""

import io
import re
import zipfile

import pytest

from reportsmith import (
    Inline, Report, bold, code, footnote, italic, link, math, ref, strike, sub, sup,
)
from reportsmith.inline import has_span, without_spans
from reportsmith.toc import plain_text


def report(*parts):
    r = Report("T", date="")
    r.paragraph(list(parts))
    return r


def html(*parts):
    out = report(*parts).to_html(full_document=False)
    return re.search(r"<p>(.*)</p>", out, re.DOTALL).group(1)


def latex(*parts):
    return report(*parts).to_latex(full_document=False).strip()


def markdown(*parts):
    return report(*parts).to_markdown().split("\n\n", 1)[1].strip()


def word(r):
    return zipfile.ZipFile(io.BytesIO(r.to_docx())).read("word/document.xml").decode()


class TestModel:
    def test_plain_text_spans_are_unchanged(self):
        assert bold("x") == Inline("bold", "x")
        assert bold(["a", "b"]) == Inline("bold", "ab")
        assert link("x", "u") == Inline("link", "x", "u")

    def test_text_is_the_plain_text(self):
        span = bold(["see ", link(italic("this"), "u"), footnote("note")])
        assert span.text == "see this"
        assert plain_text([span]) == "see this"

    def test_plain_text_approximates_nested_math(self):
        assert plain_text([bold(["r = ", math(r"\alpha^2")])]) == "r = α²"

    def test_same_style_inside_itself_is_unwrapped(self):
        assert bold(bold("x")) == bold("x")
        assert bold(["a ", italic(["b ", bold("c")])]) == bold(["a ", italic("b c")])

    @pytest.mark.parametrize("inner", [link("a", "b"), ref("x"), footnote("n"), bold(link("a", "b"))])
    def test_links_cannot_contain_links(self, inner):
        with pytest.raises(ValueError, match="can't contain another link"):
            link(["x", inner], "u")

    def test_helpers_look_inside_spans(self):
        parts = ["a", bold(["b", footnote("n")])]
        assert has_span(parts, "footnote") and not has_span(parts, "math")
        assert without_spans(parts, "footnote") == ["a", bold("b")]

    def test_spans_stay_hashable(self):
        assert hash(bold(italic("x"))) == hash(bold(italic("x")))


class TestFormats:
    def test_html(self):
        assert html(bold(link("d", "u"))) == '<strong><a href="u">d</a></strong>'
        assert html(link(["a ", bold("b")], "u")) == '<a href="u">a <strong>b</strong></a>'
        assert html(sup(italic("<n>"))) == "<sup><em>&lt;n&gt;</em></sup>"

    def test_markdown(self):
        assert markdown(bold(italic("x"))) == "***x***"
        assert markdown(link(bold("x"), "u")) == "[**x**](u)"
        assert markdown(strike(["a ", code("b")])) == "~~a `b`~~"
        assert markdown(sub(italic("i"))) == "<sub>*i*</sub>"

    def test_latex(self):
        assert latex(bold(italic("a_b"))) == r"\textbf{\emph{a\_b}}"
        assert latex(bold(link("d", "https://e.org"))) == r"\textbf{\href{https://e.org}{d}}"

    def test_nested_footnote_is_numbered_once(self):
        r = report(bold(["a", footnote("one")]), footnote("two"))
        out = r.to_html(full_document=False)
        assert out.count('id="fn-1"') == out.count('id="fn-2"') == 1

    def test_heading_with_nested_footnote_in_latex(self):
        r = Report("T")
        r.section(bold(["Title", footnote("n")]))
        assert r"\section[{\textbf{Title}}]{\textbf{Title\footnote{n}}}" in r.to_latex()

    def test_toc_links_do_not_nest(self):
        r = Report("T")
        r.toc()
        r.section(bold(link("Docs", "https://e.org")))
        nav = re.search(r"<nav.*?</nav>", r.to_html(), re.DOTALL).group()
        assert '<a href="#docs"><strong>Docs</strong></a>' in nav

    def test_nested_math_loads_mathjax(self):
        assert "MathJax" in report(bold(math("x"))).to_html()

    def test_word_combines_properties(self):
        xml = word(report(bold(italic("both")), link(bold("site"), "https://e.org")))
        assert '<w:rPr><w:b/><w:i/></w:rPr><w:t xml:space="preserve">both' in xml
        assert re.search(r'<w:hyperlink r:id="\w+"[^>]*><w:r><w:rPr><w:rStyle w:val="Hyperlink"/><w:b/>', xml)

    def test_word_keeps_nested_math_inline(self):
        assert "\u200b" in word(report(bold(math("x"))))

    def test_label_prefix_reaches_nested_refs(self):
        part = Report("P")
        part.table(["a"], [["1"]], caption="C", label="t")
        part.paragraph(bold(["see ", ref("t")]))
        r = Report("T")
        r.extend(part, label_prefix="p-")
        assert '<strong>see <a href="#tbl-p-t"' in r.to_html()


class TestPdf:
    @pytest.fixture(autouse=True)
    def _needs(self):
        pytest.importorskip("fpdf")
        pytest.importorskip("pypdf")

    def test_text_and_link(self):
        from pypdf import PdfReader

        r = report("See ", bold(["the ", link(italic("full docs"), "https://e.org/x")]), ".", sup(bold("2")))
        r.table([bold(italic("H"))], [[link(bold("cell"), "https://e.org/y")], [bold(["a ", italic("b")])]])
        page = PdfReader(io.BytesIO(r.to_pdf())).pages[0]
        text = page.extract_text()
        assert "See the full docs." in text and "cell" in text and "a b" in text
        assert "**" not in text and "__" not in text
        uris = {a.get_object()["/A"]["/URI"] for a in page["/Annots"]}
        assert uris == {"https://e.org/x", "https://e.org/y"}

    def test_cell_markup(self):
        from fpdf import FPDF

        from reportsmith import PdfRenderer

        cell = PdfRenderer()._cell_text
        pdf = FPDF()
        assert cell(pdf, [link(bold("x"), "u")]) == "**[x](u)**"
        assert cell(pdf, [link(bold("x"), "u")], heading=True) == "[x](u)"
        assert cell(pdf, [bold(italic("x"))]) == "**__x__**"
