"""Merged cells, lists of figures and tables, and landscape sections."""

import io
import re
import zipfile

import pytest

from reportsmith import CaptionList, Cell, Cover, ListElement, Report, Section, Table, footnote, ref
from reportsmith.renderers.docx import placeholder_png


def part(r, name="word/document.xml"):
    return zipfile.ZipFile(io.BytesIO(r.to_docx())).read(name).decode()


def pages(r):
    """(width > height, text) for each PDF page."""
    pytest.importorskip("fpdf")
    pypdf = pytest.importorskip("pypdf")
    return [
        (p.mediabox.width > p.mediabox.height, p.extract_text())
        for p in pypdf.PdfReader(io.BytesIO(r.to_pdf())).pages
    ]


def merged(**options):
    r = Report("T", date="")
    r.table(
        ["Region", "Q1", "Q2"],
        [[Cell("North", rowspan=2, background="blue"), "1", "2"], ["3", "4"], ["South", Cell("none", colspan=2)]],
        **options,
    )
    return r


class TestMergedCells:
    def test_grid(self):
        t = merged().children[0]
        assert [len(row) for row in t.rows] == [3, 3, 3]
        assert t.spans == {(0, 0): (2, 1), (2, 1): (1, 2)}
        assert t.merged == {(1, 0): (0, 0), (2, 2): (2, 1)}
        assert [c[0] for c in t.row_cells(1)] == [1, 2]

    def test_styles_follow_their_cell(self):
        t = Table(["A", "B"], [[Cell("x", rowspan=2), "1"], [Cell("2", bold=True)]])
        assert t.style_at(1, 1).bold and not t.style_at(1, 0)

    @pytest.mark.parametrize("rows, message", [
        ([[Cell("x", colspan=2), "y"]], "fills 3 columns"),
        ([[Cell("x", rowspan=2), "y"]], "past the last row"),
        ([[Cell("x", rowspan=2), "y"], ["a", "b"]], "fills 3 columns"),
        ([["a", Cell("x", rowspan=2)], [Cell("y", colspan=2)]], "fills 3 columns"),
        ([[Cell("x", colspan=2, rowspan=2)], []], "no cells of its own"),
        ([["a"]], "Row 0 has 1 cells, expected 2"),
    ])
    def test_bad_grids(self, rows, message):
        with pytest.raises(ValueError, match=message):
            Table(["A", "B"], rows)

    def test_overlap(self):
        with pytest.raises(ValueError, match="overlap"):
            Table(["A", "B", "C"], [["a", Cell("x", rowspan=2), "c"], [Cell("y", colspan=2)]])

    @pytest.mark.parametrize("value", [0, -1, 1.5, True, "2"])
    def test_bad_spans(self, value):
        with pytest.raises(ValueError, match="colspan"):
            Cell("x", colspan=value)

    def test_footer_and_groups(self):
        t = Table(["A", "B"], [], footer=[Cell("all", colspan=2)], header_groups=[Cell("G", colspan=2)])
        assert t.footer_cells() == [(0, ["all"], 2)]
        assert t.header_groups == [(0, ["G"], 2)]
        for option in ("footer", "header_groups"):
            with pytest.raises(ValueError, match=option):
                Table(["A", "B"], [], **{option: ["one"]})
            with pytest.raises(ValueError, match="rowspan"):
                Table(["A"], [], **{option: [Cell("x", rowspan=2)]})
        with pytest.raises(TypeError, match="header_groups"):
            Table(["A"], [], header_groups=[Cell("x", bold=True)])
        with pytest.raises(TypeError, match="header_groups"):
            Table([Cell("A", colspan=2)], [])

    def test_groups_for_data(self):
        t = Table.from_records([{"a": 1, "b": 2}], header_groups=[Cell("G", colspan=2)])
        assert t.header_groups[0][2] == 2

    def test_markdown(self):
        md = merged(header_groups=["", Cell("Half", colspan=2)]).to_markdown()
        assert "| Region | Half: Q1 | Half: Q2 |" in md
        assert "|  | 3 | 4 |" in md and "| South | none |  |" in md

    def test_html(self):
        html = merged(header_groups=["", Cell("Half", colspan=2)], footer=[Cell("all", colspan=2), "9"]).to_html()
        assert '<th colspan="2" scope="colgroup" style="text-align:center">Half</th>' in html
        assert ' rowspan="2" style=' in html and '<td colspan="2"' in html
        body = html.split("<tbody>")[1].split("</tbody>")[0]
        assert [row.count("<td") for row in body.split("</tr>")[:3]] == [3, 2, 2]

    def test_latex(self):
        tex = merged(header_groups=["", Cell("Half", colspan=2)]).to_latex()
        assert "\\usepackage{multirow}" in tex
        assert " & \\multicolumn{2}{c}{Half} \\\\\n\\cmidrule(lr){2-3}\n" in tex
        assert "\\multicolumn{2}{l}{none}" in tex
        # The text goes in the last row, and the page can't break before it.
        assert "\\cellcolor[HTML]{DBEAFE} & 1 & 2 \\\\*\n\\cellcolor[HTML]{DBEAFE}\\multirow{-2}{*}{North} & 3" in tex
        assert "multirow" not in Report("T").table(["A"], [["x"]]).to_latex()

    def test_word(self):
        xml = part(merged(header_groups=["", Cell("Half", colspan=2)]))
        assert xml.count('<w:gridSpan w:val="2"/>') == 2
        assert xml.count('<w:vMerge w:val="restart"/>') == xml.count('<w:vMerge w:val="continue"/>') == 1
        assert xml.count("<w:tblHeader/>") == 2

    def test_pdf(self):
        text = pages(merged(header_groups=["", Cell("Half", colspan=2)], striped=True))[0][1]
        assert "Half" in text and text.count("North") == 1 and "none" in text


def captioned():
    r = Report("T", date="")
    r.list_of_figures().list_of_tables()
    r.page_break()
    r.table(["A"], [["x"]], caption="Costs", label="costs")
    r.page_break()
    r.figure(placeholder_png(20, 10), caption="Trend & more")
    r.table(["A"], [["x"]])
    return r


class TestCaptionLists:
    def test_kind(self):
        with pytest.raises(ValueError, match="kind"):
            CaptionList("equation")

    def test_only_in_a_report(self):
        section = Section("S")
        section.list_of_figures()
        r = Report("T").extend(section)
        assert r.children == []

    def test_markdown(self):
        md = captioned().to_markdown()
        assert "**List of figures**\n\n- Figure 1: Trend & more\n\n**List of tables**\n\n- Table 1: Costs\n" in md

    def test_html_links(self):
        html = captioned().to_html()
        for target in re.findall(r'<li><a href="#([^"]+)">(?:Figure|Table)', html):
            assert f'id="{target}"' in html
        assert '<a href="#tbl-costs">Table 1: Costs</a>' in html
        assert '<a href="#figure-1">Figure 1: Trend &amp; more</a>' in html

    def test_ids_only_when_listed(self):
        r = Report("T").table(["A"], [["x"]], caption="C")
        assert 'id="table-1"' not in r.to_html()

    def test_latex(self):
        r = Report("T", language="pl")
        r.list_of_tables().list_of_figures(title="Pictures")
        r.table(["A"], [["x"]], caption="C")
        tex = r.to_latex()
        assert "{\\renewcommand{\\listtablename}{Spis tabel}\\listoftables}" in tex
        assert "listoffigures" not in tex  # nothing to list

    def test_word_fields(self):
        xml = part(captioned())
        assert 'TOC \\h \\z \\c "Figure"' in xml and 'TOC \\h \\z \\c "Table"' in xml
        assert " SEQ Figure \\* ARABIC " in xml and " SEQ Table \\* ARABIC " in xml
        for anchor in re.findall(r'w:anchor="([^"]+)"', xml):
            assert f'w:name="{anchor}"' in xml

    def test_pdf_page_numbers(self):
        text = pages(captioned())[0][1]
        assert re.search(r"Figure 1: Trend & more\s*3", text)
        assert re.search(r"Table 1: Costs\s*2", text)

    def test_pdf_with_a_toc(self):
        r = Report("T", date="")
        r.toc().list_of_tables(title="")
        for i in range(60):  # a list longer than a page
            r.table(["A"], [["x"]], caption=f"No. {i}")
        found = pages(r)
        last = next(i for i, (_, text) in enumerate(found, 1) if re.search(r"Table 60:\s+No. 59\s*$", text, re.M) and "x" in text)
        listed = "".join(text for _, text in found[:4])
        assert re.search(rf"Table 60: No. 59\s*{last}\b", listed)

    def test_empty(self):
        r = Report("T", date="").list_of_figures()
        assert "List of" not in r.to_markdown() + r.to_html() + r.to_latex() + part(r)
        assert "List of" not in pages(r)[0][1]


def turned(**options):
    r = Report("T", date="", header="{title} head", **options)
    r.paragraph("before")
    s = r.section("Wide", landscape=True)
    s.paragraph("inside")
    s.section("Inner", landscape=True).paragraph("deeper")
    r.section("After").paragraph("after")
    return r


class TestLandscape:
    def test_pdf(self):
        found = pages(turned())
        assert [wide for wide, _ in found] == [False, True, False]
        assert "deeper" in found[1][1] and "after" in found[2][1]

    @pytest.mark.parametrize("start", ["cover", "toc", "break"])
    def test_pdf_no_blank_page_before(self, start):
        r = Report("T", date="", cover=Cover() if start == "cover" else None)
        if start == "toc":
            r.toc()
        elif start == "break":
            r.paragraph("x").page_break()
        r.section("Wide", landscape=True).paragraph("inside")
        found = pages(r)
        assert [wide for wide, _ in found] == [False, True]
        assert found[0][1].count("\n1") <= 1  # one page number, not two on top of each other

    def test_pdf_breaks_keep_the_orientation(self):
        r = Report("T", date="")
        s = r.section("Wide", landscape=True)
        s.paragraph("a").page_break().paragraph("b")
        s.table(["A"], [["x"]] * 60)
        r.page_break()
        r.paragraph(["end", footnote("note")])
        found = [wide for wide, _ in pages(r)]
        assert found[0] is False and found[-1] is False and len(found) > 4 and all(found[1:-1])

    def test_already_landscape(self):
        from reportsmith import Page

        r = turned(page=Page(orientation="landscape"))
        assert all(wide for wide, _ in pages(r))
        assert "pdflscape" not in r.to_latex() and "rs-landscape" not in r.to_html()
        assert part(r).count("<w:sectPr>") == 1

    def test_html(self):
        html = turned().to_html()
        assert html.count('<div class="rs-landscape">') == 1
        assert "size: 210mm 297mm" in html and "size: 297mm 210mm" in html
        assert "rs-landscape" not in Report("T").paragraph("x").to_html()

    def test_latex(self):
        r = turned()
        r.children[1].figure("a.png", caption="C", label="c").image("b.png", "alt")
        tex = r.to_latex()
        assert "\\usepackage{pdflscape}" in tex
        inside = tex.split("\\begin{landscape}")[1].split("\\end{landscape}")[0]
        assert "\\captionof{figure}{C}\\label{fig:c}" in inside and "\\captionof*{figure}{alt}" in inside
        assert "\\begin{figure}" not in inside and "after" not in inside

    def test_word(self):
        xml = part(turned())
        sizes = re.findall(r'<w:pgSz w:w="(\d+)" w:h="(\d+)"', xml)
        assert [int(w) > int(h) for w, h in sizes] == [False, True, False]
        assert xml.count("<w:titlePg/>") == 1

    def test_word_no_blank_pages(self):
        r = Report("T", cover=True)
        for name in ("One", "Two"):
            r.section(name, landscape=True).paragraph("x")
        xml = part(r)
        # The cover, then one section each; the last is the document's own.
        assert xml.count("<w:sectPr>") == 3
        assert xml.count('w:orient="landscape"') == 2
        r = Report("T")
        r.paragraph("x").page_break()
        r.section("Wide", landscape=True)
        assert '<w:br w:type="page"/>' not in part(r)

    def test_markdown_unchanged(self):
        assert "## Wide\n\ninside" in turned().to_markdown()


def test_nested_list_indentation():
    r = Report("T", date="")
    r.numbered_list(["One", ListElement(["a", ListElement(["b"], ordered=True)]), "Two"], start=9)
    assert "9. One\n   - a\n     1. b\n10. Two" in r.to_markdown()


def test_latex_page_number_keeps_its_space():
    assert "Page \\thepage{} of" in Report("T", footer="Page {page} of {pages}").to_latex()


def test_ref_to_merged_table():
    r = Report("T").paragraph(ref("x"))
    r.table(["A", "B"], [[Cell(ref("x"), colspan=2)]], caption="C", label="x")
    assert "Table 1" in r.to_markdown()
