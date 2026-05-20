# AGENTS.md

Vendor-neutral guidance for any AI coding agent (Codex, aider, Cursor, etc.)
working in this repo. Claude-specific guidance is in `CLAUDE.md`; most of it
applies here too — read both if the distinction matters.

## What this repo is

A toolkit that turns AI-tutored lesson drafts into polished artifacts:

- `tools/session_to_pdf.py` — markdown → dark-mode PDF with math and SVG
- `tools/session_to_podcast.py` — markdown → two-voice MP3 podcast + `.cue` chapters
- `tools/anim_engine.py` — a Python/Pillow/ffmpeg animation engine with TTS
- `scripts/speak-edge` — Bash wrapper to speak text via Edge TTS

Four independent tools, glued by a shared dark visual theme (for the visual
artifacts) and a shared `fix_pronunciation()` layer (for the spoken ones).

## Before you make changes

1. **Read `CLAUDE.md`.** The architectural overview, extension points, and
   intentional-minimalism notes apply to any agent.
2. **No build/test step to run.** This is Python scripts + one Bash wrapper.
   Linting isn't enforced; match surrounding style.
3. **Dependencies are deliberately thin.** Don't add packages casually.
   Pillow, markdown, edge-tts, plus system ffmpeg and Chromium, are the
   whole list. New deps need a clear justification.

## Working norms

- **Keep the three tools independent.** `session_to_pdf.py` doesn't import
  from `anim_engine.py` and vice versa. The shared styling is copy-pasted
  theme constants, intentionally — so you can yank one tool without the rest.
- **Prefer inline SVG over PNG assets.** Animation frames are already PNG;
  static illustrations in session markdown should stay SVG with
  `currentColor` so they reflow with light/dark themes.
- **When editing the HTML template in `session_to_pdf.py`,** preserve the
  `@page { margin: 0 }` rule — it's what gives the PDF its edge-to-edge dark
  background. Removing it brings back Chromium's default white margin.
- **TTS narration** goes through `fix_pronunciation()` regardless of backend.
  Add new acronym rules to `PRONUNCIATION_FIXES` (generic) or pass
  `extra_pronunciation=` for per-animation overrides (domain-specific).

## Directory conventions

```
tools/       Python entry points the user runs directly
scripts/     Bash wrappers / CLIs
examples/    Reference inputs/outputs a new user can run as-is
.claude/     Claude-specific config (skills, settings)
```

Output (MP4s, PDFs, generated HTML) is not checked in. A user's tutoring
project keeps its own `sessions/` and `sessions/assets/` alongside their
content, not here.

## What's out of scope

- **No web server / no API surface.** Everything is CLI. If a feature implies
  a server, it belongs in a different project.
- **No proprietary TTS providers.** Edge TTS is free and adequate; Piper is
  the fully-offline fallback. Don't add OpenAI/ElevenLabs/etc. to this repo
  without the owner's approval.
- **No bundlers, no UI frameworks, no WebGL.** This is Python + ffmpeg +
  Chromium headless. Keep it that way.
