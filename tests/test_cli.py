"""The command line tool: reportsmith build."""

import datetime
import io
import re
import subprocess
import sys
import zipfile

import pytest

from reportsmith.cli import main, split_front_matter

DOC = "# Q3 *Review*\n\nIntro.\n\n## Costs\n\n| A | B |\n|---|--:|\n| x | 1 |\n"


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def build(folder, text, *options, out="out.html"):
    (folder / "in.md").write_text(text, encoding="utf-8")
    assert main(["build", "in.md", "-o", out, *options]) == 0
    return (folder / out).read_text(encoding="utf-8")


class TestOutputs:
    def test_several_formats(self, folder, capsys):
        (folder / "in.md").write_text(DOC, encoding="utf-8")
        assert main(["build", "in.md", "-o", "a.html", "-o", "new/b.docx", "-o", "c.tex", "-o", "d.md"]) == 0
        assert (folder / "new/b.docx").read_bytes().startswith(b"PK")
        assert "\\section{Costs}" in (folder / "c.tex").read_text(encoding="utf-8")
        assert capsys.readouterr().out.count("Wrote ") == 4

    def test_pdf(self, folder):
        pytest.importorskip("fpdf")
        (folder / "in.md").write_text(DOC, encoding="utf-8")
        assert main(["build", "in.md", "-o", "a.pdf"]) == 0
        assert (folder / "a.pdf").read_bytes().startswith(b"%PDF")

    def test_standard_input(self, folder, monkeypatch):
        monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO("żółć".encode())))
        assert main(["build", "-", "-o", "a.md"]) == 0
        assert (folder / "a.md").read_text(encoding="utf-8") == "# Report\n\nżółć\n"

    def test_as_a_module(self, folder):
        (folder / "in.md").write_text(DOC, encoding="utf-8")
        import reportsmith

        root = str(__import__("pathlib").Path(reportsmith.__file__).parent.parent)
        code = f"import sys; sys.path.insert(0, {root!r}); import runpy; sys.argv[1:] = ['--version']; " \
               "runpy.run_module('reportsmith', run_name='__main__')"
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert done.returncode == 0 and done.stdout.strip() == f"reportsmith {reportsmith.__version__}"


class TestTitle:
    def test_only_top_heading_is_the_title(self, folder):
        html = build(folder, DOC)
        assert "<h1>Q3 Review</h1>" in html and html.count("Q3 Review") == 2  # and <title>
        assert "<h2>Costs</h2>" in html

    def test_given_title_keeps_the_heading(self, folder):
        html = build(folder, DOC, "--title", "Other")
        assert "<h1>Other</h1>" in html and "<h2>Q3 <em>Review</em></h2>" in html

    def test_same_title_is_not_repeated(self, folder):
        assert build(folder, "---\ntitle: T\n---\n# T\n\nx").count("T</h") == 1

    def test_file_name(self, folder):
        (folder / "q3_sales-report.md").write_text("# A\n\n# B", encoding="utf-8")
        assert main(["build", "q3_sales-report.md", "-o", "o.md"]) == 0
        assert (folder / "o.md").read_text(encoding="utf-8").startswith("# Q3 sales report\n\n## A")


class TestSettings:
    def test_options(self, folder):
        html = build(
            folder, DOC, "--author", "Ann", "--date", "today", "--lang", "pl", "--toc", "--section-numbers",
            "--page", "letter", "--landscape", "--margins", "10,20", "--accent", "#0f766e", "--font", "Georgia",
            "--header", "{title}", "--footer", "", "--html-theme", "light",
        )
        assert datetime.date.today().isoformat() in html and "Autor:" in html and "Spis treści" in html
        assert '<span class="section-number">1</span> Costs' in html
        assert "size: 279.4mm 215.9mm;" in html and "margin: 10mm 20mm 10mm 20mm;" in html
        assert "--accent: #0f766e" in html and '"Georgia"' in html
        assert "prefers-color-scheme" not in html and "counter(page)" not in html

    def test_no_date_unless_given(self, folder):
        assert "Date:" not in build(folder, DOC)

    def test_front_matter(self, folder):
        text = (
            "---\ntitle: 'It''s Q3'\nauthor: [Ann, Bob]\ndate: 2026-10-01  # draft\nkeywords:\n  - a\n  - b\n"
            "section-numbers: 1\ntoc: yes\npage: 200x100\nmargins: [10, 15]\nfooter: [\"\", \"\", \"{page}\"]\n"
            "accent: \"#0f766e\"\nlayout: post\n---\n\n## One\n"
        )
        html = build(folder, text)
        assert "It&#x27;s Q3" in html and "Ann, Bob" in html and "2026-10-01</div>" in html
        assert 'content="a, b"' in html and '<nav class="toc"' in html and "size: 200mm 100mm" in html
        assert "@bottom-right" in html and "#0f766e" in html

    def test_command_line_wins(self, folder):
        html = build(folder, "---\ntitle: A\ntoc: true\n---\n## S", "--title", "B", "--no-toc")
        assert "<h1>B</h1>" in html and "<nav" not in html

    def test_own_front_matter_is_read_back(self, folder):
        from reportsmith import Report

        first = Report('Say "hi"', author="Ann", date="May", keywords=["k"], language="de")
        first.save_markdown(folder / "r.md", front_matter=True)
        matter, rest = split_front_matter((folder / "r.md").read_text(encoding="utf-8"))
        assert matter == {"title": 'Say "hi"', "author": "Ann", "date": "May", "keywords": ["k"], "lang": "de"}
        assert rest.strip().startswith("# Say")

    @pytest.mark.parametrize("text", ["---\n\nafter a rule\n\n---\n", "---\ntitle: never closed", "text\n---\na: b\n---", ""])
    def test_not_front_matter(self, text):
        assert split_front_matter(text) == ({}, text)

    def test_math_off(self, folder):
        assert "MathJax" in build(folder, "$x$")
        assert "MathJax" not in build(folder, "$x$", "--no-math")


class TestImages:
    @pytest.fixture
    def picture(self, folder):
        from reportsmith.renderers.docx import placeholder_png

        (folder / "doc").mkdir()
        (folder / "doc" / "my pic.png").write_bytes(placeholder_png(30, 20))
        (folder / "doc" / "in.md").write_text("![Alt](my%20pic.png)", encoding="utf-8")

    def test_paths_follow_the_output(self, folder, picture, capsys):
        assert main(["build", "doc/in.md", "-o", "a.html", "-o", "doc/b.html", "-o", "c.tex", "-o", "d.docx"]) == 0
        assert 'src="doc/my%20pic.png"' in (folder / "a.html").read_text(encoding="utf-8")
        assert 'src="my%20pic.png"' in (folder / "doc/b.html").read_text(encoding="utf-8")
        assert "{doc/my pic.png}" in (folder / "c.tex").read_text(encoding="utf-8")
        import zipfile

        assert any(n.endswith(".png") for n in zipfile.ZipFile(folder / "d.docx").namelist())
        assert "warning" not in capsys.readouterr().err

    def test_missing_image_warns(self, folder, capsys):
        build(folder, "![x](nope.png)\n\n![y](https://e.org/y.png)")
        err = capsys.readouterr().err
        assert "warning: image not found: nope.png" in err and "e.org" not in err


class TestErrors:
    @pytest.mark.parametrize("args, message", [
        (["missing.md", "-o", "a.html"], "missing.md"),
        (["in.md", "-o", "a.xyz"], "extension"),
        (["in.md", "-o", "./in.md"], "is the input file"),
        (["in.md", "-o", "a.html", "--page", "a9"], "Unknown page size"),
        (["in.md", "-o", "a.html", "--margins", "1cm"], "millimetres"),
        (["in.md", "-o", "a.html", "--accent", "teal"], "Invalid accent"),
        (["bad.md", "-o", "a.html"], "isn't UTF-8"),
    ])
    def test_message_and_status(self, folder, capsys, args, message):
        (folder / "in.md").write_text(DOC, encoding="utf-8")
        (folder / "bad.md").write_bytes(b"\xff\xfe\x00")
        assert main(["build", *args]) == 1
        out = capsys.readouterr()
        assert re.match(r"reportsmith: error: .*", out.err) and message in out.err and not out.out
        assert (folder / "in.md").read_text(encoding="utf-8") == DOC

    @pytest.mark.parametrize("args", [[], ["build", "in.md"], ["nope"]])
    def test_usage(self, args, capsys):
        with pytest.raises(SystemExit) as exc:
            main(args)
        assert exc.value.code == 2


def test_figures_and_caption_lists(tmp_path):
    from reportsmith.renderers.docx import placeholder_png

    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "my pic.png").write_bytes(placeholder_png(20, 10))
    source = tmp_path / "in" / "doc.md"
    source.write_text(
        "---\nlist_of_tables: true\n---\nSee [@fig:a].\n\n![Alt](my%20pic.png){#fig:a}\n\n| A |\n|---|\n| 1 |\n\n: Costs\n",
        encoding="utf-8",
    )
    out = [tmp_path / "out" / f"doc.{e}" for e in ("md", "html", "tex", "docx")]
    assert main(["build", str(source), "--list-of-figures", *(a for o in out for a in ("-o", str(o)))]) == 0
    md = out[0].read_text(encoding="utf-8")
    assert "- Figure 1: Alt" in md and "- Table 1: Costs" in md and "](../in/my%20pic.png)" in md
    assert 'src="../in/my pic.png"' in out[1].read_text(encoding="utf-8")
    assert "{../in/my pic.png}" in out[2].read_text(encoding="utf-8")
    with zipfile.ZipFile(out[3]) as z:
        assert any(n.startswith("word/media/") for n in z.namelist())
