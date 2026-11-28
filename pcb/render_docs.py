#!/usr/bin/env python3
"""Board pictures for the docs -> docs/img/pcb_*.png

    python3 pcb/render_docs.py           (needs kicad-cli and rsvg-convert)

Plots copper layers to SVG with kicad-cli and rasterises them, which gives the same
pixels on every run.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLOTS = [  # (board, layers, mirror, output, width in px)
    ("tube", "F.Cu,F.Silkscreen,Edge.Cuts", False, "pcb_tube_top", 900),
    ("tube", "B.Cu,B.Silkscreen,B.Fab,Edge.Cuts", True, "pcb_tube_bottom", 900),
    ("tube_panel", "F.Cu,F.Silkscreen,Edge.Cuts", False, "pcb_tube_panel", 900),
    ("base", "F.Cu,F.Silkscreen,Edge.Cuts", False, "pcb_base_top", 2600),
    ("base", "B.Cu,B.Silkscreen,Edge.Cuts", True, "pcb_base_bottom", 2600),
]


def main() -> None:
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for board, layers, mirror, name, width in PLOTS:
            svg = Path(tmp) / f"{name}.svg"
            cmd = ["kicad-cli", "pcb", "export", "svg", "--mode-single", "--layers", layers,
                   "--exclude-drawing-sheet", "--fit-page-to-board", "-o", str(svg), str(ROOT / "pcb" / f"{board}.kicad_pcb")]
            if mirror:
                cmd.insert(4, "--mirror")
            subprocess.run(cmd, check=True, capture_output=True)
            subprocess.run(["rsvg-convert", "-w", str(width), "-b", "white", "-o", str(out / f"{name}.png"), str(svg)], check=True)
            print(f"docs/img/{name}.png")


if __name__ == "__main__":
    main()
