#!/usr/bin/env python3
"""Convert a session markdown file to PDF via headless Chromium.

Preserves:
- Inline SVG blocks written as ```svg\n<svg>...</svg>\n```
- LaTeX math ($...$ inline, $$...$$ display) via MathJax from CDN
- Fenced code blocks
- Tables

Usage:  python3 tools/session_to_pdf.py sessions/session-03-...md
Output: sessions/session-03-...pdf
"""

import html as htmllib
import os
import pathlib
import re
import subprocess
import sys

import markdown

HTML_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{title}</title>
<script>
window.MathJax = {{
  tex: {{ inlineMath: [['$','$']], displayMath: [['$$','$$']] }},
  svg: {{ fontCache: 'global' }},
  startup: {{ typeset: true }}
}};
</script>
<script async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js"></script>
<style>
  :root {{
    --bg:           #1e1e1e;
    --fg:           #d4d4d4;
    --fg-strong:    #f0f0f0;
    --fg-muted:     #9c9c9c;
    --rule:         #3c3c3c;
    --code-bg:      #2d2d2d;
    --code-block:   #252526;
    --code-border:  #333333;
    --inline-fg:    #ce9178;
    --link:         #569cd6;
    --quote-bar:    #569cd6;
    --th-bg:        #2a2a2a;
  }}
  html, body {{ background: var(--bg); color: var(--fg); }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    max-width: 880px;
    margin: 2em auto;
    padding: 0 1.2em;
    line-height: 1.6;
    font-size: 14px;
  }}
  h1, h2, h3, h4 {{ color: var(--fg-strong); }}
  h1 {{ border-bottom: 2px solid var(--rule); padding-bottom: 0.25em; }}
  h2 {{ border-bottom: 1px solid var(--rule); padding-bottom: 0.2em; margin-top: 1.9em; }}
  h3 {{ margin-top: 1.5em; }}
  code {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    background: var(--code-bg);
    color: var(--inline-fg);
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 88%;
  }}
  pre {{
    background: var(--code-block);
    border: 1px solid var(--code-border);
    padding: 12px 14px;
    border-radius: 6px;
    overflow-x: auto;
    font-size: 12.5px;
    line-height: 1.5;
  }}
  pre code {{ background: transparent; color: var(--fg); padding: 0; font-size: 100%; }}
  table {{ border-collapse: collapse; margin: 1em 0; width: 100%; }}
  th, td {{ border: 1px solid var(--rule); padding: 6px 10px; text-align: left; vertical-align: top; }}
  th {{ background: var(--th-bg); color: var(--fg-strong); }}
  blockquote {{ border-left: 3px solid var(--quote-bar); margin-left: 0; padding-left: 1em; color: var(--fg-muted); }}
  svg {{ display: block; margin: 1.2em auto; max-width: 100%; height: auto; color: var(--fg); }}
  hr {{ border: none; border-top: 1px solid var(--rule); margin: 2em 0; }}
  a {{ color: var(--link); }}
  /* MathJax emits its own <svg> for math — override the top-level SVG rule
     above so math renders inline (not centered block) inside paragraphs. */
  mjx-container svg {{ display: inline-block !important; margin: 0 !important; width: auto !important; max-width: none !important; }}
  mjx-container[display="true"] {{ display: block !important; margin: 0.8em auto !important; text-align: center; }}
  /* MathJax inherits body color via currentColor */
  mjx-container, mjx-container svg {{ color: var(--fg) !important; }}
  /* Print polish */
  @page {{ margin: 0; size: A4; }}
  @media print {{
    html, body {{
      background: var(--bg) !important;
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
    }}
    body {{
      margin: 0;
      max-width: none;
      padding: 1.6cm 1.8cm;
      font-size: 11pt;
      box-sizing: border-box;
    }}
    pre, svg, table {{ page-break-inside: avoid; }}
    h1, h2, h3 {{ page-break-after: avoid; }}
  }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def _placeholder_token(tag: str, idx: int) -> str:
    return f"\x00{tag}_{idx}\x00"


def extract_svgs(text: str):
    """Pull ```svg ... ``` fenced blocks out before markdown sees them."""
    svgs = []

    def repl(m):
        svgs.append(m.group(1))
        return _placeholder_token("SVG", len(svgs) - 1)

    new = re.sub(r"```svg\n(.*?)\n```", repl, text, flags=re.DOTALL)
    return new, svgs


def extract_math(text: str):
    """Pull $$...$$ and $...$ out before markdown mangles underscores/asterisks."""
    displays = []
    inlines = []

    def repl_disp(m):
        displays.append(m.group(1))
        return _placeholder_token("DISP", len(displays) - 1)

    def repl_inl(m):
        inlines.append(m.group(1))
        return _placeholder_token("INL", len(inlines) - 1)

    text = re.sub(r"\$\$(.+?)\$\$", repl_disp, text, flags=re.DOTALL)
    text = re.sub(r"(?<!\\)\$(?!\s)(.+?)(?<!\s|\\)\$", repl_inl, text)
    return text, displays, inlines


def restore(html: str, chunks, tag: str, wrap=lambda s: s) -> str:
    for i, chunk in enumerate(chunks):
        html = html.replace(_placeholder_token(tag, i), wrap(chunk))
    return html


def md_to_html(md_path: pathlib.Path) -> str:
    text = md_path.read_text()
    title_match = re.search(r"^#\s+(.*)", text, re.MULTILINE)
    title = title_match.group(1) if title_match else md_path.stem

    text, svgs = extract_svgs(text)
    text, displays, inlines = extract_math(text)

    md = markdown.Markdown(extensions=["fenced_code", "tables", "attr_list"])
    body = md.convert(text)

    body = restore(body, svgs, "SVG")
    body = restore(body, displays, "DISP", lambda s: f"$${s}$$")
    body = restore(body, inlines, "INL", lambda s: f"${s}$")

    return HTML_TEMPLATE.format(title=htmllib.escape(title), body=body)


def html_to_pdf(html_path: pathlib.Path, pdf_path: pathlib.Path):
    cmd = [
        "chromium",
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=15000",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.absolute()}",
        f"file://{html_path.absolute()}",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if result.returncode != 0:
        raise RuntimeError(
            f"chromium failed (exit {result.returncode}):\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )


def convert(md_path: pathlib.Path):
    if not md_path.exists():
        raise FileNotFoundError(md_path)
    html_path = md_path.with_suffix(".html")
    pdf_path = md_path.with_suffix(".pdf")

    html = md_to_html(md_path)
    html_path.write_text(html)
    try:
        html_to_pdf(html_path, pdf_path)
    finally:
        if html_path.exists():
            html_path.unlink()
    return pdf_path


def main(argv):
    if len(argv) < 2:
        print("usage: session_to_pdf.py <session.md> [<session.md> ...]", file=sys.stderr)
        sys.exit(2)
    for arg in argv[1:]:
        p = pathlib.Path(arg)
        out = convert(p)
        print(f"-> {out}")


if __name__ == "__main__":
    main(sys.argv)
