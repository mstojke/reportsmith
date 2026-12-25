"""Markdown input: report.markdown(...)."""

import pytest

from reportsmith import (
    Callout, CodeBlock, Equation, HorizontalRule, Image, Inline, ListElement, PageBreak, Paragraph,
    Quote, Report, Section, Table, TaskList, bold, code, footnote, italic, link, math, strike, sub,
)
from reportsmith.inline import LINE_BREAK


def read(text, **options):
    r = Report("T", date="")
    assert r.markdown(text, **options) is r
    return r.children


def inline(text, **options):
    (paragraph,) = read(text, **options)
    assert isinstance(paragraph, Paragraph)
    return paragraph.parts


class TestInline:
    @pytest.mark.parametrize("text, parts", [
        ("a **b** *c* __d__ _e_", ["a ", bold("b"), " ", italic("c"), " ", bold("d"), " ", italic("e")]),
        ("***x***", [italic(bold("x"))]),
        ("**a *b* c**", [bold(["a ", italic("b"), " c"])]),
        ("~~old~~ ~5", [strike("old"), " ~5"]),
        ("snake_case_name 2 * 3 * 4", ["snake_case_name 2 * 3 * 4"]),
        (r"\*x\* 5 &lt; 6 &copy; &nope;", ["*x* 5 < 6 © &nope;"]),
        ("`a*b` `` c`d ``", [code("a*b"), " ", code("c`d")]),
        ("[**d**](https://e.org 'Title')", [link(bold("d"), "https://e.org")]),
        ("**[d](https://e.org/a_(b))**", [bold(link("d", "https://e.org/a_(b)"))]),
        ("see https://e.org/x.", ["see ", link("https://e.org/x", "https://e.org/x"), "."]),
        ("<https://e.org> <a@b.co>", [link("https://e.org", "https://e.org"), " ", link("a@b.co", "mailto:a@b.co")]),
        ("H<sub>2</sub>O", ["H", sub("2"), "O"]),
        ("one\ntwo", ["one two"]),
        ("one  \ntwo\\\nthree<br>four", ["one", LINE_BREAK, "two", LINE_BREAK, "three", LINE_BREAK, "four"]),
        ("[not a link] [x]", ["[not a link] [x]"]),
        ("**open and *half", ["**open and *half"]),
    ])
    def test_syntax(self, text, parts):
        assert inline(text) == parts

    def test_reference_links(self):
        assert inline("[A][x], [x] and [y]\n\n[X]: <https://e.org> 'T'\n") == [
            link("A", "https://e.org"), ", ", link("x", "https://e.org"), " and [y]"]

    @pytest.mark.parametrize("url", ["javascript:alert(1)", "JavaScript:x", "data:text/html,x", "#anchor", ""])
    def test_unsafe_and_anchor_links_keep_only_text(self, url):
        assert inline(f"[**x**]({url})") == [bold("x")]

    def test_encoded_scheme(self):
        assert inline("[x](java&#115;cript:alert)") == ["x"]

    def test_html_is_text(self):
        (p,) = read("<script>alert(1)</script>")
        assert p.parts == ["<script>alert(1)</script>"]

    def test_math(self):
        assert inline("energy $E = mc^2$.") == ["energy ", math("E = mc^2"), "."]
        assert inline("from $5 to $10, or $3/$4") == ["from $5 to $10, or $3/$4"]
        assert inline("$x$", math=False) == ["$x$"]

    def test_footnotes(self):
        assert inline("a[^1] b[^2]\n\n[^1]: See [docs](https://e.org),\n    *really*.") == [
            "a", footnote("See docs (https://e.org), really."), " b[^2]"]

    def test_footnote_inside_link_moves_out(self):
        assert inline("[a[^1]](https://e.org)\n\n[^1]: n") == [link("a", "https://e.org"), footnote("n")]

    def test_images_in_text(self):
        assert inline("logo ![Alt](https://e.org/a.png) x") == ["logo ", link("Alt", "https://e.org/a.png"), " x"]
        assert inline("[![Alt](a.png)](https://e.org) x") == [link("Alt", "https://e.org"), " x"]
        assert inline("**![Alt](a.png)** x") == [bold("Alt"), " x"]


class TestBlocks:
    def test_headings_become_sections(self):
        intro, a, c = read("intro\n\n## A\n\none\n\n#### B ##\n\ntwo\n\nC\n---\n\nthree")
        assert isinstance(intro, Paragraph)
        assert a.title_parts == ["A"] and a._level == 2
        assert isinstance(a.children[1], Section) and a.children[1]._level == 3
        assert c.title_parts == ["C"] and c._level == 2

    def test_nested_under_the_section_it_is_added_to(self):
        r = Report("T")
        with r.section("S") as s:
            s.markdown("# X\n\ntext")
        assert r.children[0].children[0]._level == 3

    def test_code(self):
        a, b, c = read("```python title\nx = 1\n\n  y\n```\n\n    indented\n\n~~~\n```\n~~~")
        assert (a.source, a.language) == ("x = 1\n\n  y", "python")
        assert (b.source, b.language) == ("indented", "")
        assert isinstance(c, CodeBlock) and c.source == "```"

    def test_unclosed_fence_runs_to_the_end(self):
        assert read("```\na\n# b")[0].source == "a\n# b"

    def test_nested_list(self):
        (el,) = read("- a\n  wrapped\n- b\n    - c\n\n- d")
        assert el.items[0] == ["a wrapped"] and el.items[3] == ["d"]
        assert isinstance(el.items[2], ListElement) and el.items[2].items == [["c"]]

    def test_bullets_two_spaces_under_a_number(self):
        (el,) = read("1. a\n  - b\n    more\n2. c")
        assert el.ordered and el.items[1].items == [["b more"]] and el.items[2] == ["c"]

    def test_numbering_continues_after_code(self):
        first, block, rest = read("3. one\n\n   ```sh\n   run\n   ```\n\n4. two\n5. three")
        assert (first.start, rest.start) == (3, 4)
        assert block.source == "run" and rest.items == [["two"], ["three"]]

    def test_second_paragraph_of_an_item(self):
        (el,) = read("- a\n\n  b\n- c")
        assert el.items == [["a", LINE_BREAK, "b"], ["c"]]

    def test_changing_the_bullet_starts_a_new_list(self):
        assert len(read("- a\n* b\n1. c")) == 3

    def test_number_in_wrapped_text_is_not_a_list(self):
        assert inline("built in\n1986. A year") == ["built in 1986. A year"]

    def test_tasks(self):
        (el,) = read("- [x] **done**\n- [ ] todo")
        assert isinstance(el, TaskList) and el.items == [(True, [bold("done")]), (False, ["todo"])]

    def test_table(self):
        before, table = read("text\n| A | B | C |\n|:-:|--:|---|\n| `x\\|y` | **1** |\n| a<br>b | 2 | 3 | 4 |\n\nend")[:2]
        assert before.parts == ["text"] and isinstance(table, Table)
        assert table.align == ["center", "right", "left"]
        assert table.rows == [[[code("x|y")], [bold("1")], []], [["a", LINE_BREAK, "b"], ["2"], ["3"]]]

    def test_quote(self):
        quote, block, last = read("> a\nlazy\n>\n> ```\n> x\n> ```\n> # H")
        assert isinstance(quote, Quote) and quote.parts == ["a lazy"]
        assert isinstance(block, CodeBlock)
        assert last.parts == [bold("H")]

    def test_alert(self):
        (el,) = read("> [!WARNING]\n> Careful.\n>\n> ## Why\n> - x")
        assert isinstance(el, Callout) and el.kind == "warning" and len(el.children) == 3
        assert "[!NOPE]" in read("> [!NOPE]\n> x")[0].parts[0]

    def test_in_a_callout(self):
        r = Report("T")
        r.callout("tip").markdown("# H\n\ntext")
        assert not any(isinstance(c, Section) for c in r.children[0].children)

    def test_image_math_rules_and_breaks(self):
        els = read('![Alt](a.png "Title")\n\n$$\nx^2 \\tag{1}\n$$\n\n***\n\n<!-- hidden\n\nnote -->\n\n'
                   '<div style="break-after: page"></div>\n\n```math\ny\n```')
        assert [type(e) for e in els] == [Image, Equation, HorizontalRule, PageBreak, Equation]
        assert (els[0].src, els[0].alt, els[0].title) == ("a.png", "Alt", "Title")
        assert els[1].tex == "x^2"

    def test_empty_and_wrong_type(self):
        assert read("") == [] and read("\n \n") == []
        with pytest.raises(TypeError, match="needs a string"):
            Report("T").markdown(b"x")

    def test_windows_line_endings_and_tabs(self):
        (el,) = read("- a\r\n\t- b\r\n")
        assert el.items[1].items == [["b"]]


class TestWhole:
    TEXT = (
        "Intro with **bold *both*** and [a **link**](https://e.org).\n\n## One\n\n1. a\n2. b\n\n   ```\n   code\n   ```\n\n"
        "3. c\n\n| A | B |\n|---|--:|\n| x | **1** |\n\n> [!NOTE]\n> note\n\n### Two\n\n> quote\n\nline  \nbreak[^1]\n\n[^1]: foot\n"
    )

    def test_round_trip(self):
        first = Report("T", date="").markdown(self.TEXT).to_markdown()
        again = Report("T", date="").markdown(first.split("\n", 1)[1]).to_markdown()
        assert again == first

    def test_every_format(self):
        r = Report("T").markdown(self.TEXT)
        assert '<ol start="3">' in r.to_html() and "line<br>" in r.to_html()
        assert "\\setcounter{enumi}{2}" in r.to_latex() and "line\\newline\n" in r.to_latex()
        assert r.to_docx().startswith(b"PK")

    def test_pdf(self):
        pytest.importorskip("fpdf")
        assert Report("T").markdown(self.TEXT).to_pdf().startswith(b"%PDF")

    def test_deep_nesting_and_unclosed_syntax_finish(self):
        for text in (">" * 3000, "- " * 3000, "[" * 3000, "*a **b " * 1000, "<sub>" * 3000, "a](" * 3000):
            Report("T").markdown(text).to_html()


class TestListStart:
    def test_formats(self):
        r = Report("T").numbered_list(["a", "b"], start=4)
        assert '<ol start="4">' in r.to_html()
        assert "4. a\n5. b" in r.to_markdown()
        assert "\\setcounter{enumi}{3}" in r.to_latex()

    def test_nested_counter_in_latex(self):
        r = Report("T").numbered_list(["a", ListElement(["b"], ordered=True, start=3)])
        assert "\\setcounter{enumii}{2}" in r.to_latex()

    def test_word(self):
        import io
        import zipfile

        data = Report("T").numbered_list(["a"], start=4).to_docx()
        assert '<w:start w:val="4"/>' in zipfile.ZipFile(io.BytesIO(data)).read("word/numbering.xml").decode()

    def test_negative(self):
        with pytest.raises(ValueError):
            ListElement(["a"], ordered=True, start=-1)


def test_line_break_has_plain_text():
    assert LINE_BREAK == Inline("break", "\n")


def report_from(text, **options):
    r = Report("T", date="")
    r.markdown(text, **options)
    return r


class TestAttributes:
    def test_figure(self):
        from reportsmith import Figure

        figure = report_from('![A **bold** chart](a%20b.png "Sales"){#fig:a width=50%}').children[0]
        assert isinstance(figure, Figure)
        assert (figure.caption, figure.alt, figure.label, figure.width) == ("Sales", "A bold chart", "fig:a", 0.5)
        assert report_from("![Alt](a.png){#x}").children[0].caption == "Alt"

    def test_plain_image_is_not_numbered(self):
        assert type(report_from("![Alt](a.png)").children[0]).__name__ == "Image"

    def test_figure_in_a_list(self):
        r = report_from("- item\n\n  ![Alt](a.png){#x}\n")
        assert [type(c).__name__ for c in r.children] == ["ListElement", "Figure"]

    @pytest.mark.parametrize("text, message", [
        ("![](a.png){#x}", "caption"),
        ("![a](a.png){width=500px}", "percentage"),
        ("![a](a.png){width=0%}", "percentage"),
        ("![a](https://x.y/a.png){#x}", "local"),
    ])
    def test_bad_figures(self, text, message):
        with pytest.raises(ValueError, match=message):
            report_from(text)

    @pytest.mark.parametrize("before, after", [
        ("", "\nTable: Costs *by* team {#tbl:c .striped}"),
        ("", ": Costs by\nteam {#tbl:c .striped}"),
        ("Table: Costs by team {#tbl:c .striped}\n\n", ""),
    ])
    def test_table_caption(self, before, after):
        r = report_from(f"{before}| A |\n|---|\n| 1 |\n{after}\n\nend")
        table, end = r.children
        assert (table.caption, table.label, table.striped) == ("Costs by team", "tbl:c", True)
        assert end.parts == ["end"]

    def test_table_without_caption(self):
        assert report_from("| A |\n|---|\n| 1 |\n\nTables: none").children[0].caption == ""

    def test_equation_and_section(self):
        r = report_from("# One {#sec:one .landscape}\n\n$$ x $$ {#eq:x}\n\nTwo {#two}\n===")
        assert [(s.label, s.landscape) for s in r.children] == [("sec:one", True), ("two", False)]
        assert r.children[0].children[0].label == "eq:x"

    @pytest.mark.parametrize("text", ["Set {1, 2}", "Text {word}", "Code \\\\{#x}", "A {#}"])
    def test_other_braces_are_text(self, text):
        section = report_from(f"# {text}").children[0]
        assert section.label == "" and "{" in "".join(map(str, section.title_parts))

    def test_references(self):
        md = report_from(
            "See [@fig:a], [@fig:a; @sec:s], @fig:a. and [the *chart*](#fig:a); not a@fig:a, @other or [@smith2020].\n\n"
            "![Alt](a.png){#fig:a}\n\n# S {#sec:s}"
        ).to_markdown()
        assert "See Figure 1, Figure 1, S, Figure 1. and the chart; not a@fig:a, @other or [@smith2020]." in md

    def test_unknown_prefixed_reference(self):
        with pytest.raises(ValueError, match="fig:nope"):
            report_from("[@fig:nope]").to_markdown()

    def test_reference_across_calls(self):
        r = report_from("[@fig:a] [it](#fig:a)")
        r.markdown("![Alt](a.png){#fig:a}")
        assert "Figure 1 it\n" in r.to_markdown()

    def test_reference_in_a_link_and_a_note(self):
        md = report_from("[see @x](https://x.y)[^1]\n\n[^1]: Note @x\n\n# S {#x}").to_markdown()
        assert "see S" in md and "Note @x" in md

    @pytest.mark.parametrize("text", [
        "{" + "a=b=" * 50_000 + '"}', "{a=" + "b=c " * 50_000 + "!}", "{" * 200_000 + "}", "{" + "#a " * 50_000 + "!}",
        "{" + ".a" * 100_000 + "}", '{a="' + "b " * 100_000 + "}",
    ])
    def test_hard_to_match_braces_are_quick(self, text):
        import time

        from reportsmith.reader import _Parser

        start = time.perf_counter()
        assert _Parser(True)._attributes(text) == (text, "", {})
        assert time.perf_counter() - start < 2


class TestHeadingLines:
    @pytest.mark.parametrize("line, expected", [
        ("# A", ("A", 1)), ("   ###### A b ", ("A b", 6)), ("#\tA", ("A", 1)), ("#", ("", 1)), ("# #", ("", 1)),
        ("## A ##  ", ("A", 2)), ("# A ####### ", ("A", 1)), ("# C#", ("C#", 1)), ("# A # b", ("A # b", 1)),
        ("# A # #", ("A #", 1)), ("#A", None), ("####### A", None), ("    # A", None), ("", None), ("A # B", None),
    ])
    def test_syntax(self, line, expected):
        from reportsmith.reader import _heading_line

        assert _heading_line(line) == expected

    @pytest.mark.parametrize("line", [
        "# x" + " " * 200_000 + "y", "# x" + "\t" * 200_000 + "y", "# " + "# " * 100_000 + "y",
        "# x " + "#" * 200_000 + "y", "#" * 200_000, " " * 200_000 + "#",
    ])
    def test_long_lines_are_quick(self, line):
        import time

        from reportsmith.reader import _heading_line

        start = time.perf_counter()
        _heading_line(line)
        assert time.perf_counter() - start < 2
