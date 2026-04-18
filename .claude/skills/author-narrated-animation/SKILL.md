---
name: author-narrated-animation
description: Create a short narrated MP4 animation to explain a concept that benefits from motion. Uses the Pillow + TTS + ffmpeg engine at `tools/anim_engine.py`. Copy `tools/anim_example.py` as a starting point, rewrite SCENES with (narration, frame-renderer) pairs, run. Output goes to `out/<name>.mp4`.
---

# Authoring a narrated animation

Use this skill when a concept is easier to *see move* than read about — an
algorithm stepping through state, values evolving over time, data flowing
through a pipeline. Keep animations short (60–120 seconds) and tightly
scoped — one idea per video.

## The workflow

1. **Open `tools/anim_example.py`**. It's a working reference: a binary
   search visualization with ~5 scenes. Read it end-to-end.

2. **Copy it** to a new file: `tools/anim_<topic>.py`.

3. **Rewrite `SCENES`**. Each scene is:
   - `narration` — the text the TTS will read. Duration of speech sets
     scene duration.
   - `render(t)` — a function that returns a `PIL.Image` for `t ∈ [0, 1]`
     (normalized progress within the scene). Use `ease_in_out(t)` for
     smooth interpolation.

4. **Draw frames** using `PIL.ImageDraw` on images from `new_frame()`. Use
   theme constants from `anim_engine` (`FG`, `BLUE`, `GREEN`, etc.) so the
   output matches any sibling PDF.

5. **Add domain-specific pronunciation fixes** if narration mentions
   acronyms the base `PRONUNCIATION_FIXES` dict doesn't cover. Either pass
   `extra_pronunciation=[(pattern, replacement), ...]` to
   `render_animation()`, or edit `PRONUNCIATION_FIXES` in `anim_engine.py`.

6. **Run** the driver to render:
   ```bash
   python3 tools/anim_<topic>.py
   # or use local piper:
   python3 tools/anim_<topic>.py --backend piper
   # or override voice:
   python3 tools/anim_<topic>.py --voice en-GB-SoniaNeural
   ```

## What to verify after rendering

- **Audio sync.** Frames should line up with the narration. If they drift,
  your `render(t)` function probably depends on something that resets
  between scenes — consider simplifying.
- **Pronunciation.** Extract a short clip around any acronym and listen.
  If it sounds wrong, add to `PRONUNCIATION_FIXES`.
- **Visual density.** A talking-head video has text; yours shouldn't. If
  a frame has more than ~10 lines of text, consider splitting it across
  scenes or replacing text with shape.

## When NOT to build an animation

- If a static SVG in the session markdown would carry the same information,
  use that. It's cheaper to produce, easier to diff, and renders inline in
  the PDF.
- If you're animating for aesthetics rather than explanation (e.g., "nicer
  to look at"), skip it. Every animation is 2–3 MB of binary in the repo
  and can't be diffed.
