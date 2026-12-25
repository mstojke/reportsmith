"""Demo: merged cells, a landscape section, lists of figures and tables, and
captions, labels and references in Markdown.

Run from anywhere:

    python examples/layout_example.py

Outputs are written to ``examples/output/``.
"""

from pathlib import Path

from reportsmith import Cell, Report, ref

OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)

SUMMARY = """
Revenue grew in every region ([@tbl:growth]). Growth compounds as in [@eq:growth];
[the full table](#tbl:regions) has every quarter.

| Region   | Growth |
|:---------|-------:|
| EMEA     |    12% |
| Americas |     8% |

Table: Growth by region {#tbl:growth}

$$ g = \\left(\\frac{r_4}{r_1}\\right)^{1/3} - 1 $$ {#eq:growth}

## Method {#sec:method}

Figures are unaudited. Quarters follow the calendar year.
"""

report = Report(
    "Regional Revenue",
    author="Finance",
    footer="Page {page} of {pages}",
)
report.toc()
report.list_of_tables()

with report.section("Summary") as s:
    s.markdown(SUMMARY)

with report.section("All regions", landscape=True) as s:
    s.paragraph(["In EUR million. See ", ref("sec:method"), " for how these were counted."])
    s.table(
        ["Region", "Segment", "Q1", "Q2", "Q3", "Q4"],
        [
            [Cell("EMEA", rowspan=2, bold=True), "Retail", "1.10", "1.15", "1.19", "1.24"],
            ["Wholesale", "0.42", "0.44", "0.47", "0.49"],
            [Cell("Americas", rowspan=2, bold=True), "Retail", "0.95", "0.97", "1.01", "1.04"],
            ["Wholesale", Cell("Not reported", colspan=2, color="gray"), "0.31", "0.33"],
        ],
        header_groups=["", "", Cell("First half", colspan=2), Cell("Second half", colspan=2)],
        footer=[Cell("Total", colspan=2), "2.47", "2.56", "2.98", "3.10"],
        align=["left", "left", "right", "right", "right", "right"],
        caption="Revenue by region and segment",
        label="tbl:regions",
    )

with report.section("Next steps") as s:
    s.paragraph("The next review is in January.")

for name in ("layout_report.md", "layout_report.html", "layout_report.tex", "layout_report.pdf", "layout_report.docx"):
    try:
        path = report.save(OUT / name)
    except ImportError:
        print(f"Skipped {name} (install with: pip install reportsmith[pdf])")
    else:
        print(f"Wrote {path}")
