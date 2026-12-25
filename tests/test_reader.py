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
