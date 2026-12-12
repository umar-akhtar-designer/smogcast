"""
SmogCast - render REPORT.md to a submission PDF.

Markdown -> styled HTML -> headless Chrome -> PDF. No LaTeX required.

Run:  python src/build_report_pdf.py
Out:  submission/SmogCast_Solution_Report.pdf
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import markdown
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "REPORT.md"
HTML = ROOT / "submission" / "report.html"
PDF = ROOT / "submission" / "SmogCast_Solution_Report.pdf"

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page { size: A4; margin: 15mm 14mm 16mm 14mm; }
* { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
  font-size: 10.3pt; line-height: 1.52; color: #14181d; margin: 0;
}
h1 { font-size: 24pt; margin: 0 0 4pt; letter-spacing: -0.02em; }
h3 { font-size: 12pt; font-weight: 500; color: #47515c; margin: 0 0 14pt; }
h2 {
  font-size: 13.5pt; margin: 22pt 0 8pt; padding-bottom: 3pt;
  border-bottom: 1px solid #dfe3e8; page-break-after: avoid;
}
h3 + p, h2 + p { margin-top: 0; }
p { margin: 0 0 7pt; }
ul, ol { margin: 0 0 8pt; padding-left: 16pt; }
li { margin-bottom: 3pt; }
strong { font-weight: 600; }
hr { border: 0; border-top: 1px solid #e6e9ee; margin: 16pt 0; }
table {
  border-collapse: collapse; width: 100%; font-size: 8.9pt;
  margin: 8pt 0 12pt; page-break-inside: avoid;
}
th, td { border: 1px solid #d6dbe2; padding: 4pt 6pt; text-align: left; vertical-align: top; }
th { background: #f4f6f9; font-weight: 600; }
img { max-width: 100%; height: auto; margin: 8pt 0 2pt; page-break-inside: avoid; }
p > em:only-child { display: block; font-size: 8.8pt; color: #5b6774; margin-bottom: 10pt; }
code {
  font-family: "SF Mono", Menlo, Consolas, monospace; font-size: 8.7pt;
  background: #f1f4f8; padding: 0.5pt 3pt; border-radius: 3px;
}
pre {
  background: #f7f9fb; border: 1px solid #e2e7ee; border-radius: 4px;
  padding: 8pt; font-size: 7.6pt; line-height: 1.25; overflow: hidden;
  page-break-inside: avoid; white-space: pre;
}
pre code { background: none; padding: 0; font-size: 7.6pt; }
blockquote { border-left: 3px solid #c8d0da; margin: 8pt 0; padding-left: 10pt; color: #47515c; }
"""


def main() -> None:
    if not SRC.exists():
        sys.exit(f"missing {SRC}")
    body = markdown.markdown(
        SRC.read_text(),
        extensions=["tables", "fenced_code", "sane_lists", "attr_list"],
    )
    # the HTML is written into submission/, so make figure paths absolute
    body = body.replace('src="figures/', f'src="{ROOT.as_uri()}/figures/')
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>SmogCast — Solution Report</title><style>{CSS}</style>"
        f"</head><body>{body}</body></html>"
    )
    HTML.parent.mkdir(parents=True, exist_ok=True)
    HTML.write_text(html)

    if not Path(CHROME).exists():
        sys.exit("Chrome not found — open submission/report.html and print to PDF manually")

    cmd = [
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--no-pdf-header-footer", "--virtual-time-budget=15000",
        f"--print-to-pdf={PDF}", HTML.as_uri(),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if not PDF.exists():
        # older Chrome builds do not understand --no-pdf-header-footer
        cmd = [c for c in cmd if c != "--no-pdf-header-footer"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if not PDF.exists():
        sys.exit(f"PDF not produced\n{r.stderr[-800:]}")

    pages = len(PdfReader(str(PDF)).pages)
    print(f"wrote {PDF.relative_to(ROOT)}  ({PDF.stat().st_size/1024:.0f} KB, {pages} pages)")


if __name__ == "__main__":
    main()
