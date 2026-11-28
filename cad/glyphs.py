"""Single-stroke, nixie-style numerals (an original geometric design).

Each glyph is a list of polylines in a unit box (x 0..1, y 0..1, y up).
`glyph_mm(sym, w, h)` scales into a w x h box (origin bottom-left, y up).

Single strokes suit edge-lit acrylic: the laser scores a thin line (vector
engrave), and the scattered light looks like a glowing nixie cathode wire.
"""
from __future__ import annotations

import math

Pt = tuple[float, float]


def arc(cx: float, cy: float, rx: float, ry: float, a0: float, a1: float, step: float = 4.0) -> list[Pt]:
    """Elliptical arc from angle a0 to a1 (degrees, CCW positive; a1 < a0 = clockwise)."""
    n = max(2, int(abs(a1 - a0) / step) + 1)
    return [
        (cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / (n - 1))),
         cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / (n - 1))))
        for k in range(n)
    ]


def _six() -> list[list[Pt]]:
    bowl = arc(0.5, 0.29, 0.5, 0.29, 0, 360)
    stem = arc(1.08, 0.29, 1.08, 0.74, 180, 113)
    return [bowl, stem]


def _rot180(paths: list[list[Pt]]) -> list[list[Pt]]:
    return [[(1 - x, 1 - y) for x, y in p] for p in paths]


def _two() -> list[list[Pt]]:
    top = arc(0.5, 0.735, 0.5, 0.265, 162, -28)
    end = top[-1]
    return [top + [(0.0, 0.0), (1.0, 0.0)]]


def _three() -> list[list[Pt]]:
    bowl = arc(0.5, 0.3, 0.5, 0.3, 104, -152)
    return [[(0.06, 1.0), (0.94, 1.0), bowl[0]] + bowl[1:]]


def _five() -> list[list[Pt]]:
    bowl = arc(0.5, 0.31, 0.5, 0.31, 148, -150)
    return [[(0.93, 1.0), (0.13, 1.0), bowl[0]] + bowl[1:]]


UNIT: dict[str, list[list[Pt]]] = {
    "0": [arc(0.5, 0.5, 0.5, 0.5, 90, 450)],
    "1": [[(0.30, 0.86), (0.52, 1.0), (0.52, 0.0)]],
    "2": _two(),
    "3": _three(),
    "4": [[(0.74, 0.0), (0.74, 1.0), (0.0, 0.31), (1.0, 0.31)]],
    "5": _five(),
    "6": _six(),
    "7": [[(0.0, 1.0), (1.0, 1.0), (0.34, 0.0)]],
    "8": [arc(0.5, 0.775, 0.42, 0.225, 270, -90), arc(0.5, 0.275, 0.5, 0.275, 90, 450)],
    "9": _rot180(_six()),
}


def glyph_mm(sym: str, w: float, h: float) -> list[list[Pt]]:
    """Polylines for `sym` in a w x h box, origin bottom-left, y up (mm)."""
    if sym == ".":
        # decimal point: small disc in the lower-right corner, drawn as 3 rings so a
        # single vector-engrave pass fills it; r = 1.1 mm
        cx, cy = w - 1.1, 1.1
        return [arc(cx, cy, r, r, 0, 360, 12) for r in (1.1, 0.7, 0.3)]
    return [[(x * w, y * h) for x, y in p] for p in UNIT[sym]]


def path_length(paths: list[list[Pt]]) -> float:
    return sum(math.dist(a, b) for p in paths for a, b in zip(p, p[1:]))
