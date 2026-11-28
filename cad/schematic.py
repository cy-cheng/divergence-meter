"""Logical schematic of one tube board -> docs/img/schematic_tube.(svg|png)

    uv run cad/schematic.py

A plain circuit drawing: the header, the 11 LEDs in data-chain order and the two
capacitors. It is generated from pcb/tube_info.json, so it always matches the board.
(For pictures of the real parts see cad/pictorial.py.)
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LIGHT_STYLE = """
.bg{fill:#ffffff}
.t{font:13px 'IBM Plex Sans',Arial,sans-serif;fill:#16181a}
.ts{font:10.5px 'IBM Plex Mono',monospace;fill:#5d636a}
.tb{font:600 13px 'IBM Plex Sans',Arial,sans-serif;fill:#16181a}
.tl{font:600 15px 'IBM Plex Sans',Arial,sans-serif;fill:#16181a;letter-spacing:.04em}
.tsym{font:600 20px 'IBM Plex Mono',monospace;fill:#d4570a}
.box{fill:#f1f3f4;stroke:#5d636a;stroke-width:1.2}
.opt{stroke-dasharray:5 4}
.w5{stroke:#d33a32;stroke-width:2.2;fill:none}
.wg{stroke:#16181a;stroke-width:2.2;fill:none}
.wd{stroke:#d98a00;stroke-width:2.2;fill:none}
.wi{stroke:#3d7fd6;stroke-width:1.8;fill:none}
.wk{stroke:#5d636a;stroke-width:1.6;fill:none}
.dot{fill:#16181a}.d5{fill:#d33a32}.dd{fill:#d98a00}
.pin{fill:#ffffff;stroke:#16181a;stroke-width:1.4}
.ah{fill:#d98a00}
.flag{fill:#fff3e0;stroke:#d98a00;stroke-width:1.2}
"""


class Svg:
    def __init__(self, w: int, h: int, uid: str):
        self.w, self.h, self.uid, self.parts = w, h, uid, []

    def add(self, s: str) -> None:
        self.parts.append(s)

    def path(self, pts, cls) -> None:
        self.add(f'<polyline class="{cls}" points="{" ".join(f"{x},{y}" for x, y in pts)}"/>')

    def arrow(self, pts, cls="wd") -> None:
        self.add(f'<polyline class="{cls}" points="{" ".join(f"{x},{y}" for x, y in pts)}" '
                 f'marker-end="url(#ah-{self.uid})"/>')

    def rect(self, x, y, w, h, cls="box", rx=6) -> None:
        self.add(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>')

    def text(self, x, y, s, cls="t", anchor="start") -> None:
        self.add(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{s}</text>')

    def dot(self, x, y, cls="dot", r=3.2) -> None:
        self.add(f'<circle class="{cls}" cx="{x}" cy="{y}" r="{r}"/>')

    def pin(self, x, y) -> None:
        self.add(f'<circle class="pin" cx="{x}" cy="{y}" r="4.5"/>')

    def cap(self, x, y_top, y_bot, ymid, label1, label2, lx=None) -> None:
        self.path([(x, y_top), (x, ymid - 7)], "wk")
        self.path([(x, ymid + 7), (x, y_bot)], "wk")
        self.path([(x - 13, ymid - 7), (x + 13, ymid - 7)], "wk")
        self.path([(x - 13, ymid + 7), (x + 13, ymid + 7)], "wk")
        lx = x + 18 if lx is None else lx
        self.text(lx, ymid - 2, label1, "tb")
        self.text(lx, ymid + 13, label2, "ts")

    def flag(self, x, y, label, right=True) -> None:
        w = 34
        if right:
            pts = [(x, y), (x + 8, y - 9), (x + w, y - 9), (x + w, y + 9), (x + 8, y + 9)]
            tx = x + 21
        else:
            pts = [(x, y), (x - 8, y - 9), (x - w, y - 9), (x - w, y + 9), (x - 8, y + 9)]
            tx = x - 21
        self.add(f'<polygon class="flag" points="{" ".join(f"{a},{b}" for a, b in pts)}"/>')
        self.text(tx, y + 4, label, "ts", "middle")

    def render(self, style: str | None, label: str) -> str:
        defs = (f'<defs><marker id="ah-{self.uid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
                f'markerHeight="7" orient="auto-start-reverse"><path class="ah" d="M0,0 L10,5 L0,10 z"/></marker></defs>')
        st = f"<style>{style}</style>" if style else ""
        bg = f'<rect class="bg" x="0" y="0" width="{self.w}" height="{self.h}"/>' if style else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" role="img" '
                f'aria-label="{label}">{st}{defs}{bg}' + "".join(self.parts) + "</svg>")


# ----------------------------------------------------------------------------- tube board

def tube_schematic(info: dict) -> Svg:
    chain, syms = info["chain"], info["chain_symbols"]
    n = len(chain)
    x0, pitch, bw, bh, by = 214, 92, 64, 72, 146
    xc1 = x0 + n * pitch + 70
    xc2 = xc1 + 84
    W = xc2 + 80
    s = Svg(W, 340, "tube")
    y5, yg, ym = 78, 296, by + bh / 2
    s.text(20, 28, "TUBE BOARD · one per tube", "tl")
    s.text(20, 48, "The PCB copper already makes every connection drawn here: you only solder the parts on.", "t")
    # rails
    s.path([(142, y5), (xc2, y5)], "w5")
    s.path([(142, yg), (xc2, yg)], "wg")
    s.text(150, y5 - 8, "+5 V", "ts")
    s.text(150, yg + 16, "GND", "ts")
    # J1
    s.rect(28, 112, 84, 150)
    s.text(70, 104, "J1 · to socket", "ts", "middle")
    pins = [("5V", "2", 132), ("DI", "1", 170), ("DO", "4", 208), ("G", "3", 246)]
    for name, num, y in pins:
        s.text(104, y + 4, f"{name}", "tb", "end")
        s.text(40, y + 4, f"pin {num}", "ts")
        s.pin(112, y)
    s.path([(112, 132), (142, 132), (142, y5)], "w5")
    s.path([(112, 246), (142, 246), (142, yg)], "wg")
    s.arrow([(112, 170), (186, 170), (186, ym), (x0 - 2, ym)])
    s.path([(112, 208), (150, 208)], "wd")
    s.flag(150, 208, "DO")
    # LEDs
    for k, (pidx, sym) in enumerate(zip(chain, syms)):
        bx = x0 + k * pitch
        cx = bx + bw / 2
        s.path([(cx, by), (cx, y5)], "w5")
        s.dot(cx, y5, "d5")
        s.path([(cx, by + bh), (cx, yg)], "wg")
        s.dot(cx, yg)
        s.rect(bx, by, bw, bh)
        s.text(cx, by + 17, f"D{pidx + 1}", "tb", "middle")
        s.text(cx, by + 45, "·" if sym == "." else sym, "tsym", "middle")
        s.text(cx, by + 64, f"LED {k}", "ts", "middle")
        s.text(cx + 5, by - 4, "VDD", "ts")
        s.text(cx + 5, by + bh + 13, "GND", "ts")
        if k < n - 1:
            s.arrow([(bx + bw, ym), (bx + pitch - 2, ym)])
    last = x0 + (n - 1) * pitch + bw
    s.path([(last, ym), (last + 12, ym)], "wd")
    s.flag(last + 12, ym, "DO")
    s.text(x0 - 6, ym - 8, "DIN", "ts", "end")
    # caps
    for x, a, b in ((xc1, "C1", "10 µF"), (xc2, "C2", "100 nF")):
        s.dot(x, y5, "d5")
        s.dot(x, yg)
        s.cap(x, y5, yg, ym, a, b)
    s.text(20, 326, "Big orange figure = the panel symbol that LED lights. Data runs LED 0 → LED 10 in the order the "
           "PCB traces take; firmware/tube_map.h holds the same mapping.", "ts")
    return s


def diagram() -> str:
    """Bare SVG for the viewer, which colours it with its own theme."""
    info = json.loads((ROOT / "pcb" / "tube_info.json").read_text())
    return tube_schematic(info).render(None, "Tube board circuit: 4-pin header, 11 LEDs in a data chain, 2 capacitors")


def main() -> None:
    info = json.loads((ROOT / "pcb" / "tube_info.json").read_text())
    p = ROOT / "docs" / "img" / "schematic_tube.svg"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tube_schematic(info).render(LIGHT_STYLE, "schematic_tube"))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-z", "1.6", "-o", str(p.with_suffix(".png")), str(p)], check=True)
    print(f"wrote {p.relative_to(ROOT)} (+ .png)")


if __name__ == "__main__":
    main()
