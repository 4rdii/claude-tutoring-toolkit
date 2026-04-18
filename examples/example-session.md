# Example Session — Bubble Sort Step-by-Step

Demonstrates what a tutoring session markdown looks like in this toolkit.
Render it to PDF with `python3 tools/session_to_pdf.py examples/example-session.md`
and you'll get a dark-mode document with the math, diagram, and code all
properly typeset.

---

## The idea

Bubble sort compares adjacent pairs and swaps them if out of order. Each full
pass bubbles the largest unsorted element to the end.

Worst-case time: $O(n^2)$. Best-case (already sorted, early-exit version):
$O(n)$. Space: $O(1)$ auxiliary.

Formally, after $k$ passes, the last $k$ elements are guaranteed sorted:

$$\forall\, i > n - k : \; a[i-1] \le a[i]$$

## A single pass, visualized

```svg
<svg viewBox="0 0 600 160" xmlns="http://www.w3.org/2000/svg">
  <style>
    text { fill: currentColor; font-family: ui-monospace, monospace; font-size: 14px; }
    .cell { fill: none; stroke: currentColor; stroke-width: 1.2; }
    .hi { fill: currentColor; opacity: 0.15; }
    .arrow { stroke: currentColor; stroke-width: 1.2; fill: none; marker-end: url(#a); }
    .label { font-size: 12px; opacity: 0.7; }
  </style>
  <defs>
    <marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor"/>
    </marker>
  </defs>
  <text x="20" y="30" class="label">Before pass:</text>
  <g transform="translate(20, 50)">
    <rect x="0"   y="0" width="60" height="50" class="cell"/><text x="22" y="32">5</text>
    <rect x="60"  y="0" width="60" height="50" class="cell"/><text x="82" y="32">1</text>
    <rect x="120" y="0" width="60" height="50" class="cell"/><text x="142" y="32">4</text>
    <rect x="180" y="0" width="60" height="50" class="cell"/><text x="202" y="32">2</text>
    <rect x="240" y="0" width="60" height="50" class="cell"/><text x="262" y="32">8</text>
  </g>
  <text x="340" y="30" class="label">After pass:</text>
  <g transform="translate(340, 50)">
    <rect x="0"   y="0" width="60" height="50" class="cell"/><text x="22" y="32">1</text>
    <rect x="60"  y="0" width="60" height="50" class="cell"/><text x="82" y="32">4</text>
    <rect x="120" y="0" width="60" height="50" class="cell"/><text x="142" y="32">2</text>
    <rect x="180" y="0" width="60" height="50" class="cell"/><text x="202" y="32">5</text>
    <rect x="240" y="0" width="60" height="50" class="cell" style="stroke-width:2"/>
    <text x="262" y="32">8</text>
  </g>
  <text x="340" y="130" class="label">8 is now in its final position.</text>
</svg>
```

## Reference implementation

```python
def bubble_sort(arr: list[int]) -> list[int]:
    """In-place bubble sort with an early-exit flag."""
    n = len(arr)
    for i in range(n - 1):
        swapped = False
        for j in range(n - 1 - i):
            if arr[j] > arr[j + 1]:
                arr[j], arr[j + 1] = arr[j + 1], arr[j]
                swapped = True
        if not swapped:
            # Already sorted — no swaps this pass. Break.
            break
    return arr
```

## Complexity table

| Case | Comparisons | Swaps | Reason |
|---|---|---|---|
| Already sorted | $n - 1$ | 0 | Early-exit kicks in on first pass |
| Reverse sorted | $\frac{n(n-1)}{2}$ | $\frac{n(n-1)}{2}$ | Worst possible |
| Random | $\Theta(n^2)$ avg | $\Theta(n^2)$ avg | Most pairs are out of order |

---

## Exercise

Implement bubble sort without the early-exit flag. Measure how much worse it
is on an already-sorted input of size 1,000. Expected delta: the full $O(n^2)$
pass count vs $O(n)$.
