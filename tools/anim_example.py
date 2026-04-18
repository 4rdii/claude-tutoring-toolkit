"""A minimal, domain-agnostic example animation.

Topic: binary search — the classic O(log n) search algorithm. Shows the
search window shrinking each step over a sorted array of 16 items.

This file exists as a template. Copy, rename, adapt for your own topic.

Run:
    # default (edge-tts, needs network)
    .venv/bin/python tools/anim_example.py
    # local piper
    python3 tools/anim_example.py --backend piper
Output:
    out/binary-search.mp4
"""
from __future__ import annotations
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from PIL import ImageDraw

from anim_engine import (
    Scene, render_animation, new_frame, font, font_mono,
    WIDTH, HEIGHT, FG, FG_STRONG, FG_MUTED, RULE, CARD,
    BLUE, ORANGE, GREEN, RED,
    ease_in_out,
)

# Sorted array and the target we'll search for.
ARRAY = [3, 7, 11, 14, 17, 22, 28, 31, 38, 42, 49, 55, 61, 66, 72, 79]
TARGET = 42

# Each step is (low, high, chosen_mid, result_flag) where result_flag ∈
# {"looking", "found"}. Precomputed to keep the driver simple.
STEPS = [
    (0, 15, 7, "looking"),   # mid=31 < 42 → look right
    (8, 15, 11, "looking"),  # mid=55 > 42 → look left
    (8, 10, 9, "looking"),   # mid=42 == 42 (off-by-one quirk, let's say mid=9 is element 42)
    (8, 10, 9, "found"),
]


def draw_chrome(draw, step_no: int, total: int):
    draw.text((60, 40), "Binary Search — O(log n)",
              fill=FG_STRONG, font=font(28, bold=True))
    draw.text((60, 80),
              f"Array of {len(ARRAY)} sorted ints. Find target = {TARGET}.",
              fill=FG_MUTED, font=font(16))
    draw.text((WIDTH - 180, 50),
              f"Step {step_no} / {total}",
              fill=FG_MUTED, font=font(14))


def draw_array(draw, low: int, high: int, mid: int, found: bool):
    """Draw the array as 16 cells, shade the search window, highlight mid."""
    n = len(ARRAY)
    cell_w = 64
    cell_h = 80
    total_w = cell_w * n
    x0 = (WIDTH - total_w) // 2
    y = 260

    for i, v in enumerate(ARRAY):
        x = x0 + i * cell_w
        in_window = low <= i <= high
        is_mid = (i == mid)

        # base cell
        if in_window:
            fill = CARD
            outline = BLUE
        else:
            fill = (20, 20, 20)
            outline = RULE
        draw.rectangle([(x, y), (x + cell_w - 2, y + cell_h)],
                       fill=fill, outline=outline, width=2)

        # value
        value_color = FG_MUTED if not in_window else FG_STRONG
        if is_mid:
            value_color = GREEN if found else ORANGE
        draw.text((x + 16, y + 24), str(v), fill=value_color, font=font_mono(28))

        # index
        draw.text((x + 22, y + cell_h + 6), str(i),
                  fill=FG_MUTED, font=font(11))

    # brackets for window
    bx0 = x0 + low * cell_w
    bx1 = x0 + (high + 1) * cell_w - 2
    draw.line([(bx0, y - 14), (bx1, y - 14)], fill=BLUE, width=2)
    draw.text((bx0, y - 40), f"low = {low}", fill=BLUE, font=font(13))
    draw.text((bx1 - 90, y - 40), f"high = {high}",
              fill=BLUE, font=font(13))

    # mid arrow
    mx = x0 + mid * cell_w + cell_w // 2
    arrow_y = y + cell_h + 36
    draw.polygon([(mx - 8, arrow_y), (mx + 8, arrow_y), (mx, arrow_y + 10)],
                 fill=ORANGE)
    draw.text((mx - 20, arrow_y + 14),
              "mid", fill=ORANGE, font=font(13))


def render_step(step_idx: int, t: float):
    low, high, mid, flag = STEPS[step_idx]
    img, draw = new_frame()
    draw_chrome(draw, step_idx + 1, len(STEPS))
    draw_array(draw, low, high, mid, found=(flag == "found"))

    # Status line
    mid_val = ARRAY[mid]
    if flag == "found":
        msg = f"A[{mid}] = {mid_val} == {TARGET}. Found in step {step_idx+1}."
        color = GREEN
    elif mid_val < TARGET:
        msg = f"A[{mid}] = {mid_val} < {TARGET}.  Search right half."
        color = FG_STRONG
    else:
        msg = f"A[{mid}] = {mid_val} > {TARGET}.  Search left half."
        color = FG_STRONG
    draw.text((60, HEIGHT - 80), msg, fill=color, font=font_mono(18))

    return img


def make_scene(narration: str, step_idx: int) -> Scene:
    def render(t):
        return render_step(step_idx, ease_in_out(t))
    return Scene(narration=narration, render=render)


SCENES = [
    Scene(
        narration=(
            "Binary search. We have a sorted array of sixteen integers. "
            "We're looking for the target value forty-two. "
            "A linear scan would take up to sixteen steps. "
            "Binary search does it in log base two of n — at most four steps here."
        ),
        render=lambda t: render_step(0, 0),
    ),
    make_scene(
        "Start with the whole window, indices zero through fifteen. "
        "Look at the middle element. A at seven equals thirty-one, which is less than forty-two. "
        "So the target has to be in the right half. Discard the left.",
        0,
    ),
    make_scene(
        "New window: eight through fifteen. Middle is index eleven, value fifty-five. "
        "Fifty-five is greater than forty-two. Target is in the left half of this window. "
        "Discard the right.",
        1,
    ),
    make_scene(
        "Window is now just three elements: eight, nine, ten. Middle is index nine.",
        2,
    ),
    make_scene(
        "A at nine equals forty-two. Target found. "
        "Four comparisons for sixteen elements — exactly log base two of sixteen.",
        3,
    ),
]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["piper", "edge"], default="edge")
    parser.add_argument("--voice", default=None)
    parser.add_argument("--out", default="out/binary-search.mp4")
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    p = render_animation(SCENES, out, backend=args.backend, voice=args.voice)
    print(f"-> {p}")
