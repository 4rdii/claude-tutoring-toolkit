# claude-tutoring-toolkit

A small set of tools for turning LLM-assisted tutoring (Claude, GPT, local models, anything)
into polished learning artifacts: **dark-mode PDFs with math and diagrams**, and
**short narrated animations** with synthetic voice. Built while learning Uniswap
v3/v4 internals with Claude Code, then genericized.

Use it when you want your AI tutor to produce:

- A **markdown session file** for each lesson (editable, diffable, grep-able).
- A **PDF companion** with rendered LaTeX math and inline SVG diagrams.
- An **occasional MP4** for concepts that benefit from motion (an algorithm
  stepping through its state, a value evolving over time, a pipeline moving
  data through stages).

No framework lock-in, no dependencies you can't replace, nothing cloud-hosted.

---

## What's in here

```
tools/
  session_to_pdf.py      markdown → dark-mode PDF (MathJax + inline SVG + code blocks)
  anim_engine.py         scenes → TTS → Pillow frames → MP4 (edge-tts default; piper fallback)
  anim_example.py        reference animation: "binary search explained"
scripts/
  speak-edge             CLI wrapper to speak arbitrary text via Edge TTS
examples/
  example-session.md     a minimal markdown session with SVG + math
CLAUDE.md                project guidance for Claude Code
AGENTS.md                same, vendor-neutral phrasing (codex/aider/etc.)
.claude/skills/          skill definitions Claude can invoke
```

## Dependencies

Core tools need:
- Python 3.10+ (type hints in the code use PEP 604 unions)
- `pip install pillow markdown edge-tts`
- `ffmpeg` (includes `ffplay`) — Ubuntu: `apt install ffmpeg`
- Chromium or Chrome — for PDF rendering via headless print-to-pdf

Piper (optional offline TTS) — install from <https://github.com/rhasspy/piper>
and point `PIPER_BIN` / `PIPER_VOICES_DIR` env vars at the binary and voices.

## Quickstart

### Render a session markdown to a dark-mode PDF

```bash
python3 tools/session_to_pdf.py path/to/session.md
# → path/to/session.pdf
```

The markdown can include:
- GitHub-flavored tables, fenced code blocks
- Inline SVG diagrams in ```` ```svg ... ``` ```` fenced blocks
- LaTeX math: `$inline$` or `$$display$$` (rendered with MathJax)

See `examples/example-session.md` for a compact sample.

### Render a narrated animation to MP4

```bash
# Uses edge-tts by default (needs network)
python3 tools/anim_example.py
# → out/binary-search.mp4

# Use local piper offline
python3 tools/anim_example.py --backend piper

# Different voice
python3 tools/anim_example.py --voice en-GB-SoniaNeural
```

**See the output:** [`examples/binary-search.mp4`](examples/binary-search.mp4)
ships a pre-rendered copy (~55 s, 870 KB, 720p, narrated with
`en-US-AndrewNeural`). Watch it locally or on GitHub's blob viewer to see
what the engine produces before you invest time authoring your own.

Author your own: copy `anim_example.py`, rewrite the `SCENES` list with
(narration text, frame renderer) pairs, run.

### Speak arbitrary text out loud

```bash
scripts/speak-edge "Hello. This is Edge TTS."
echo "Piped text also works" | scripts/speak-edge
VOICE=en-US-BrianNeural scripts/speak-edge "Change voice via env var."
```

---

## How it fits together

The three tools are independent — use any, skip any. What ties them is a
**consistent dark visual theme** (VS Code-esque), so the PDF, the animation,
and any spoken output from the same session feel like one artifact.

```
                 ┌──────────────────────┐
your LLM chat →  │   session-05.md      │   ← editable, canonical, diffable
                 │   (math, SVG, code)  │
                 └──────────┬───────────┘
                            │
           session_to_pdf   │             anim_engine
                            ▼
                 ┌──────────────────────┐   ┌──────────────────────┐
                 │   session-05.pdf     │   │   session-05.mp4     │
                 │   (viewer-friendly)  │   │   (narrated, 30fps)  │
                 └──────────────────────┘   └──────────────────────┘
```

Each artifact ages independently. The `.md` is the source of truth.

## Pronunciation fixes for TTS

`anim_engine.py` ships with a small regex dict that rewrites tech acronyms
before sending to TTS — so "USDC" becomes "U S D C" (letter-by-letter),
"EIP-1153" becomes "E I P 1153", etc. Extend it per-project via
`extra_pronunciation=[...]` to `render_animation()`, or edit the
`PRONUNCIATION_FIXES` list. A crypto example is included at the bottom of
`anim_engine.py` as a template.

## License

MIT — see `LICENSE`.
