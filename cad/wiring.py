"""Wiring diagrams as SVG (+ PNG via rsvg-convert):

    docs/img/schematic_tube.svg   logical schematic of one tube board (the PCB already wires it)
    (the base wiring is drawn pictorially by cad/pictorial.py)

    uv run cad/wiring.py

`diagrams()` returns the bare SVGs (class-styled, no colours) for the 3D viewer, which
colours them with its own theme tokens.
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

    def resistor(self, x0, x1, y) -> None:
        n, w = 6, (x1 - x0)
        pts = [(x0, y)] + [(x0 + w * (k + 0.5) / n, y + (-7 if k % 2 == 0 else 7)) for k in range(n)] + [(x1, y)]
        self.path(pts, "wd")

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


# ----------------------------------------------------------------------------- base wiring

def base_wiring() -> Svg:
    W, H = 1500, 680
    s = Svg(W, H, "base")
    y5, yg = 112, 630
    s.text(20, 30, "BASE WIRING · the only hand wiring in the meter", "tl")
    s.text(20, 50, "Socket pins shown as seen from above, with the tube fronts facing you. Tube 1 is the leftmost.", "t")
    notes = ["2 bus wires (5 V, GND) to all 8 sockets: ≥ 0.5 mm² / 20 AWG",
             "8 data wires: controller → tube 1, then DO → DI socket to socket",
             "keep the 74AHCT125 → tube 1 wire short (under ~20 cm)"]
    for i, t in enumerate(notes):
        s.text(620, 30 + i * 18, "• " + t, "ts")
    # buses
    s.path([(242, y5), (1480, y5)], "w5")
    s.text(600, y5 - 8, "+5 V bus", "ts")
    s.path([(12, yg), (1480, yg)], "wg")
    s.text(600, yg + 18, "GND bus", "ts")
    # USB-C power in
    s.rect(40, 70, 160, 62)
    s.text(120, 96, "USB-C 5 V in", "tb", "middle")
    s.text(120, 114, "charger, 1–2 A", "ts", "middle")
    s.text(206, 88, "+", "tb")
    s.path([(200, 92), (242, 92), (242, y5)], "w5")
    s.text(28, 112, "−", "tb")
    s.path([(40, 118), (12, 118), (12, yg)], "wg")
    # ESP32-C3
    ex, ey, ew, eh = 60, 196, 170, 214
    s.rect(ex, ey, ew, eh)
    s.text(ex + ew / 2, ey + 22, "ESP32-C3", "tb", "middle")
    s.text(ex + ew / 2, ey + 38, "SuperMini", "ts", "middle")
    s.text(ex + ew / 2, ey + 180, "own USB-C: programming", "ts", "middle")
    s.text(ex + ew / 2, ey + 196, "BOOT button = GPIO9", "ts", "middle")
    right = {"5V": 220, "GPIO4": 292, "GND": 334}
    left = {"3V3": 252, "GPIO5": 286, "GPIO6": 318}
    for name, y in right.items():
        s.pin(ex + ew, y)
        s.text(ex + ew - 8, y + 4, name, "ts", "end")
    for name, y in left.items():
        s.pin(ex, y)
        s.text(ex + 8, y + 4, name, "ts")
    s.path([(ex + ew, right["5V"]), (256, right["5V"]), (256, y5)], "w5")
    s.dot(256, y5, "d5")
    s.path([(ex + ew, right["GND"]), (244, right["GND"]), (244, yg)], "wg")
    s.dot(244, yg)
    # level shifter
    lx, ly, lw, lh = 300, 236, 150, 136
    s.rect(lx, ly, lw, lh)
    s.text(lx + lw / 2, ly + 30, "74AHCT125", "tb", "middle")
    s.text(lx + lw / 2, ly + 46, "DIP-14 · 3.3 V → 5 V", "ts", "middle")
    s.pin(lx, right["GPIO4"]); s.text(lx + 8, right["GPIO4"] + 4, "1A (2)", "ts")
    s.pin(lx, 340); s.text(lx + 8, 344, "1OE (1)", "ts")
    s.pin(lx + lw, right["GPIO4"]); s.text(lx + lw - 8, right["GPIO4"] + 4, "1Y (3)", "ts", "end")
    s.pin(lx + lw / 2, ly); s.text(lx + lw / 2 + 8, ly + 14, "VCC (14)", "ts")
    s.pin(lx + lw / 2, ly + lh); s.text(lx + lw / 2 + 8, ly + lh - 6, "GND (7)", "ts")
    s.path([(ex + ew, right["GPIO4"]), (lx, right["GPIO4"])], "wd")
    s.path([(lx, 340), (282, 340), (282, yg)], "wg")
    s.dot(282, yg)
    s.path([(lx + lw / 2, ly), (lx + lw / 2, y5)], "w5")
    s.dot(lx + lw / 2, y5, "d5")
    s.path([(lx + lw / 2, ly + lh), (lx + lw / 2, yg)], "wg")
    s.dot(lx + lw / 2, yg)
    for i, t in enumerate(["unused: 4, 10, 13 → 5 V", "5, 9, 12 → GND", "100 nF across 14 ↔ 7"]):
        s.text(lx + lw / 2 + 10, ly + lh + 22 + i * 15, t, "ts")
    # series resistor -> tube 1
    yd = right["GPIO4"]
    s.path([(lx + lw, yd), (482, yd)], "wd")
    s.resistor(482, 542, yd)
    s.text(512, yd - 14, "330 Ω", "tb", "middle")
    sx0, sp, sw, sy, sh = 600, 106, 92, 430, 84
    pin_dx = {"DI": 14, "5V": 36, "G": 58, "DO": 80}
    py = sy + 40
    s.arrow([(542, yd), (572, yd), (572, py), (sx0 + pin_dx["DI"] - 6, py)])
    # sockets
    for n in range(8):
        x = sx0 + n * sp
        s.rect(x, sy, sw, sh, rx=4)
        s.path([(x + pin_dx["5V"], y5), (x + pin_dx["5V"], py)], "w5")
        s.dot(x + pin_dx["5V"], y5, "d5")
        s.path([(x + pin_dx["G"], yg), (x + pin_dx["G"], py)], "wg")
        s.dot(x + pin_dx["G"], yg)
        for name, dx in pin_dx.items():
            s.pin(x + dx, py)
            above = name in ("DI", "G", "DO")
            s.text(x + dx, py - 11 if above else py + 19, name, "ts", "middle")
        s.text(x + 6, sy + sh - 8, f"tube {n + 1}", "tb")
        if n == 0:
            s.text(x, sy + sh + 16, "leftmost", "ts")
        if n < 7:
            s.arrow([(x + pin_dx["DO"] + 5, py), (x + sp + pin_dx["DI"] - 6, py)])
    xl = sx0 + 7 * sp + pin_dx["DO"]
    s.path([(xl + 5, py), (xl + 22, py)], "wd")
    s.text(xl + 14, py + 20, "n.c.", "ts", "middle")
    # bulk cap at the end of the bus
    s.dot(1480, y5, "d5")
    s.dot(1480, yg)
    s.cap(1480, y5, yg, 300, "1000 µF", "10 V", lx=1408)
    # optional RTC
    rx, ry, rw, rh = 60, 450, 170, 92
    s.add(f'<rect class="box opt" x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="6"/>')
    s.text(rx + rw / 2 + 10, ry + 30, "DS3231 RTC", "tb", "middle")
    s.text(rx + rw / 2 + 10, ry + 46, "optional", "ts", "middle")
    rp = {"SCL": 472, "SDA": 496, "VCC": 520}
    for name, y in rp.items():
        s.pin(rx, y)
        s.text(rx + 8, y + 4, name, "ts")
    s.path([(ex, left["3V3"]), (25, left["3V3"]), (25, rp["VCC"]), (rx, rp["VCC"])], "wi opt")
    s.path([(ex, left["GPIO5"]), (36, left["GPIO5"]), (36, rp["SDA"]), (rx, rp["SDA"])], "wi opt")
    s.path([(ex, left["GPIO6"]), (47, left["GPIO6"]), (47, rp["SCL"]), (rx, rp["SCL"])], "wi opt")
    s.pin(rx + rw / 2, ry + rh)
    s.path([(rx + rw / 2, ry + rh), (rx + rw / 2, yg)], "wg opt")
    s.dot(rx + rw / 2, yg)
    # legend
    lg = [("w5", "+5 V"), ("wg", "GND"), ("wd", "data"), ("wi opt", "I²C (optional)")]
    for i, (cls, lab) in enumerate(lg):
        x = 780 + i * 140
        s.path([(x, 664), (x + 30, 664)], cls)
        s.text(x + 38, 668, lab, "ts")
    s.text(20, 668, "Pin positions on the boxes are not the physical order: follow the labels printed on each part.", "ts")
    return s


def diagrams() -> dict[str, str]:
    info = json.loads((ROOT / "pcb" / "nixie" / "tube_info.json").read_text())
    return {
        "tube": tube_schematic(info).render(None, "Tube board circuit: 4-pin header, 11 LEDs in a data chain, 2 capacitors"),
        "base": base_wiring().render(None, "Base wiring: USB-C power, ESP32-C3, level shifter, 8 tube sockets"),
    }


def main() -> None:
    info = json.loads((ROOT / "pcb" / "nixie" / "tube_info.json").read_text())
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    # the base wiring is drawn pictorially by cad/pictorial.py (docs/img/wiring_base.*)
    for name, svg in (("schematic_tube", tube_schematic(info)),):
        p = out / f"{name}.svg"
        p.write_text(svg.render(LIGHT_STYLE, name))
        if shutil.which("rsvg-convert"):
            subprocess.run(["rsvg-convert", "-z", "1.6", "-o", str(p.with_suffix(".png")), str(p)], check=True)
        print(f"wrote {p.relative_to(ROOT)} (+ .png)")


if __name__ == "__main__":
    main()
