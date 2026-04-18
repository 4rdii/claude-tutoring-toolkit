# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with
code in this repository.

## Repository purpose

A small, opinionated toolkit for turning AI-assisted tutoring sessions into
polished learning artifacts:

- **Dark-mode PDFs** from markdown with LaTeX math and inline SVG diagrams
- **Narrated MP4 animations** via TTS (Edge neural or local Piper) + Pillow + ffmpeg
- **A speak-aloud CLI** for ad-hoc voice output

Users drive this toolkit from their own tutoring projects. This repo is the
library/template they clone.

## Architecture (5-minute orientation)

Three tools, independent, glued by a shared dark visual theme.

```
tools/session_to_pdf.py    MD file → HTML (MathJax, inline SVG) → Chromium print-to-pdf
tools/anim_engine.py       Scene[] → piper/edge-tts WAV per scene → Pillow frames → ffmpeg mux
tools/anim_example.py      Reference driver that imports anim_engine
scripts/speak-edge         Thin Bash wrapper: text → edge-tts → ffplay
```

### The markdown → PDF pipeline (`session_to_pdf.py`)

- Extracts ```` ```svg ... ``` ```` fenced blocks BEFORE markdown parsing
  (placeholder tokens; re-inserted after HTML generation so they render raw).
- Protects `$...$` / `$$...$$` math blocks similarly so the python-markdown
  parser doesn't mangle underscores or asterisks inside them.
- Wraps the generated HTML in a dark CSS template with `@page { margin: 0 }`
  so Chromium produces edge-to-edge dark pages (no white border).
- Invokes `chromium --headless=new --print-to-pdf=...`.

### The animation pipeline (`anim_engine.py`)

Canonical flow inside `render_animation(scenes, output_mp4, backend=...)`:

1. For each scene, synthesize narration to WAV — length of the WAV sets the
   scene duration, so visuals never desynchronize from speech.
2. For each scene, render `int(FPS * duration)` frames by calling
   `scene.render(t)` with `t ∈ [0, 1]` normalized within the scene.
3. Concatenate per-scene WAVs (padding with silence for `between_pause`) into
   one audio track via ffmpeg's concat demuxer.
4. Combine the PNG sequence + audio track into an MP4 via
   `ffmpeg -i frame_%06d.png -i audio.wav -c:v libx264 -c:a aac`.

TTS backends are pluggable (`backend="edge"` or `"piper"`). Both pass through
`fix_pronunciation()` first, which applies a regex dict to rewrite acronyms
(USDC → "U S D C", EIP-1153 → "E I P 1153", etc.).

### The speak-edge wrapper

Tries these Python interpreters in order until one has `edge-tts` importable:
`$EDGE_TTS_PYTHON`, `./.venv/bin/python`, `$HOME/.venv/bin/python`, system
`python3`. Synthesizes to a temp MP3, plays via `ffplay -nodisp -autoexit`.

## Teaching style (when this toolkit is used for tutoring)

Users of this toolkit typically want Claude to:

1. **Write each lesson to its own `sessions/NN-topic.md` file** rather than
   dumping long explanations into the chat. Markdown viewers handle math/SVG/
   code better than a terminal does.
2. **Include illustrations only when they carry real signal.** A bar chart
   that could be a one-line number is noise. A visualization that shows
   structure (tree layouts, sequence diagrams, state transitions) is worth it.
3. **Generate a PDF whenever a session's MD changes** (`python3
   tools/session_to_pdf.py sessions/NN-...md`). The PDF is the canonical
   viewing artifact; the MD is the source of truth.
4. **Reach for animations sparingly.** Build one when motion carries meaning
   that a frozen diagram can't — a price evolving, a value propagating
   through a pipeline, an algorithm stepping through state. Copy
   `tools/anim_example.py`, rewrite `SCENES`, run.
5. **Extend `PRONUNCIATION_FIXES`** when a new domain term enters the
   narration — otherwise TTS will say "us-dc" instead of "U S D C".

## Working in this repo

- **No build step.** Python scripts run directly. No bundler, no compiler.
- **No tests yet.** If you add them, standard `pytest` conventions apply.
- **Dependencies.** Pillow, markdown, edge-tts (Python); ffmpeg + Chromium
  (system). Piper is optional and only needed if offline TTS is required.
- **Environment variables** that change behavior:
  - `PIPER_BIN`, `PIPER_VOICES_DIR` — override piper install paths
  - `EDGE_TTS_PYTHON` — explicit python interpreter for `speak-edge`
  - `VOICE` — override default voice for `speak-edge`

## Common extensions a user might ask for

- **"Support a new TTS backend."** Add a `_synth_voice_<name>()` function to
  `anim_engine.py` and extend the `TTSBackend` Literal. Keep the WAV output
  format at 22050 Hz mono to stay compatible with the existing concat step.
- **"Change the theme colors."** All colors live as module constants in
  `anim_engine.py` (`BG`, `FG`, `BLUE`, etc.). Change them in one place.
- **"Use a different markdown flavor."** `session_to_pdf.py` uses the Python
  `markdown` package with extensions `fenced_code`, `tables`, `attr_list`.
  Add extensions as needed; the SVG/math extraction is independent of the
  markdown flavor because it runs before `md.convert()`.
- **"Render to GIF instead of MP4."** Replace the final ffmpeg call in
  `render_animation()` with a palette-generated GIF pipeline. Audio is lost
  in that format; scenes then use `min_duration` directly.

## When not to build more

This toolkit is deliberately small. It does three things, well enough. If a
feature request pushes towards "a general-purpose document pipeline" or "a
full animation framework" — that's a different project. Redirect to Manim,
Remotion, Quarto, etc.
