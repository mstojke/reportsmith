"""Demo: one theme for every format, page setup, nested styles and Markdown input.

Run from anywhere:

    python examples/theme_example.py

Outputs are written to ``examples/output/``. The body text is Markdown, as it
might come from a wiki page, a database or a language model.
"""

from pathlib import Path

from reportsmith import Page, Report, Theme, bold, italic, link

OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)

FINDINGS = """
Uptime was **99.97%**, our *best quarter **ever***. See the
[status page](https://example.com/status) for the day-by-day record.[^1]

[^1]: Measured from three regions, once a minute.

## Incidents

| Date | Service | Cause | Minutes |
|:-----|:--------|:------|--------:|
| 12 July | API | Expired certificate | 14 |
| 3 August | Search | Full disk (`/var/log`) | 9 |
| 21 September | **Checkout** | Payment provider outage | 31 |

> [!WARNING]
> Certificate renewal still depends on a manual step.

## Next steps

1. Automate certificate renewal
   - Staging first
   - Production two weeks later
2. Rotate logs before they fill the disk:

   ```sh
   logrotate --force /etc/logrotate.d/search
   ```

3. Agree a fallback payment provider

### Status

- [x] Alerts on certificate expiry
- [ ] Second payment provider
"""

report = Report(
    "Reliability Review",
    subtitle="Third quarter 2026",
    author="Platform Team",
    date="October 2026",
    header=("{title}", "", "{date}"),
    footer=("", "", "{page} / {pages}"),
    page=Page(size="letter", orientation="landscape", margins=(18, 25)),
    theme=Theme(accent="#0f766e", heading_color="#134e4a", font="Georgia"),
)
report.paragraph([
    "Prepared for the ", bold(link("operations board", "https://example.com/board")), ". ",
    italic(["All times are in ", bold("UTC"), "."]),
])
with report.section("Findings") as s:
    s.markdown(FINDINGS)

for name in ("theme_report.md", "theme_report.html", "theme_report.tex", "theme_report.pdf", "theme_report.docx"):
    try:
        path = report.save(OUT / name)
    except ImportError:
        print(f"Skipped {name} (install with: pip install reportsmith[pdf])")
    else:
        print(f"Wrote {path}")
