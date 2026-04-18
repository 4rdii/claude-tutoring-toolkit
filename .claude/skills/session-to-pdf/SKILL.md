---
name: session-to-pdf
description: Convert a lesson markdown file to a dark-mode PDF with rendered LaTeX math, inline SVG diagrams, syntax-highlighted code blocks, and edge-to-edge styling. Uses `tools/session_to_pdf.py` which invokes Chromium headless print-to-pdf under the hood. Use this skill whenever a session markdown file is created or modified.
---

# Rendering a session markdown to PDF

Lesson markdown files in a tutoring workflow often include math (`$...$`,
`$$...$$`), inline SVG diagrams (```` ```svg ... ``` ```` fenced blocks),
and code samples. Plain markdown viewers handle some of these inconsistently;
the rendered PDF is the canonical viewing artifact.

## Usage

```bash
python3 tools/session_to_pdf.py path/to/session.md
# Output: path/to/session.pdf
```

Regenerate the PDF **every time** the source markdown changes in a non-trivial
way. Small typo fixes aren't worth the regeneration, but any change to
equations, diagrams, or structure is.

## What the script handles

- **LaTeX math** — rendered via MathJax CDN. Both `$inline$` and `$$display$$`.
- **Inline SVG** — write SVG directly inside ```` ```svg ... ``` ```` fenced
  blocks. The script strips the fence and embeds the SVG as-is. Use
  `fill="currentColor"` and `stroke="currentColor"` so the diagram picks up
  the PDF's text color.
- **Fenced code blocks** — standard triple-backtick markdown, with language
  tags (``` ```solidity ``` ```python ```) if you want.
- **Tables** — GFM-style pipe tables.
- **Full dark theme, edge-to-edge.** No white margins, no background gaps.

## What to avoid in source markdown

- Don't embed raw `<img>` tags pointing at external URLs. They'll render, but
  they make the PDF depend on external availability.
- Don't use HTML entities like `&mdash;` — write the Unicode character
  directly (`—`). The markdown parser passes them through but MathJax's
  preprocessor sometimes mangles entities.
- Don't nest fenced code blocks inside lists without testing first — Python
  markdown's fenced_code extension can mis-parse indented fences.

## Troubleshooting

- **"chromium: command not found"** — install Chromium or Chrome. The script
  hardcodes the `chromium` binary name; edit `html_to_pdf()` to use
  `google-chrome` if that's what you have.
- **MathJax not rendering** — the script loads MathJax from a CDN. If you're
  offline, math won't render. Short-term: manually render to PNG via a web
  browser while online. Long-term: vendor MathJax into the repo and point
  the HTML template at a local copy.
- **SVG looks wrong** — make sure you used `currentColor` for fills and
  strokes, not hardcoded hex. Check that the `<svg>` tag has an explicit
  `viewBox` attribute so sizing is predictable.
