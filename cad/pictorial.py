"""Wiring pictures in which every part is drawn as the real object, at its real size,
with its pins where they really are.

    uv run cad/pictorial.py   -> docs/img/wiring_base.(svg|png)    the base: what connects to what
                                 docs/img/assembly_tube.(svg|png)  one tube board, solder side

Nothing here is typed in by hand twice: part and pad positions of the tube board come from
pcb/tube_info.json, and the wire list of the base picture is compared with the base board's
netlist (pcb/base_info.json).  A wire that does not exist on the board fails the build.

Part geometry sources:
  ESP32-C3 SuperMini  22.52 x 18 mm, 2 x 8 pins at 2.54 mm, rows 15.24 mm apart; pin order
                      from the espboards.dev pinout (USB-C up, component side up):
                      left = GPIO5 6 7 8 9 10 20 21, right = 5V GND 3V3 GPIO4 3 2 1 0
  74AHCT1G125         SOT-23-5 (2.9 x 1.6 mm body): 1 /OE, 2 A, 3 GND, 4 Y, 5 VCC
  0805 chip parts     2.0 x 1.25 mm; a 330 ohm resistor is marked "331"
  6x6 tactile switch  pins 6.5 x 4.5 mm apart; the two pins of each long side pair are joined
  1x4 header/socket   2.54 mm pitch; socket 8.5 mm tall
  1000 uF 10 V        radial electrolytic, 8 x 11.5 mm, leads 3.5 mm apart
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import variants

ROOT = Path(__file__).resolve().parent.parent
K = 9.0  # px per mm: boards, modules, through-hole parts
KS = 36.0  # px per mm: the three chip-size SMD parts, drawn 4x so their pins can be labelled
DISPLAY = "1.048596"  # what the eight tubes show in the picture

# Part colours are the parts' own and stay fixed; text, ground and page follow the viewer's theme.
COMMON = """
.p-pcb{fill:#191d33;stroke:#0b0d1c;stroke-width:1.5}
.p-tpcb{fill:#15171c;stroke:#000;stroke-width:1.5}
.p-gpcb{fill:#1d4a37;stroke:#0f2b20;stroke-width:1.2}
.p-gold{fill:#e2b24c;stroke:#a77a1d;stroke-width:1.1}
.p-hole{fill:#5f4a1e}
.p-metal{fill:#cfd3d9;stroke:#868c94;stroke-width:1.1}
.p-dark{fill:#33363d}
.p-chip{fill:#26282e;stroke:#0f1013;stroke-width:1}
.p-chipface{fill:#30333a}
.p-btn{fill:#e9e5da;stroke:#a9a291;stroke-width:1}
.p-plastic{fill:#232427;stroke:#050506;stroke-width:1.1}
.p-res{fill:#1c1d20;stroke:#000;stroke-width:.8}
.p-mlcc{fill:#b99b70;stroke:#7d6746;stroke-width:.8}
.p-ant{fill:#b5482f;stroke:#7a2c1b;stroke-width:.8}
.p-can{fill:#253657;stroke:#131d33;stroke-width:1.3}
.p-stripe{fill:#b9c3d8}
.p-ledb{fill:#f3efe4;stroke:#9f988a;stroke-width:.9}
.p-lens{fill:#fffbea;stroke:#d6cba9;stroke-width:.8}
.p-lit{fill:#ff8a1f}.p-glow{fill:#ff8a1f;opacity:.28}
.p-silk{font:600 12px 'IBM Plex Mono',monospace;fill:#f2f2f0}
.p-silks{font:9px 'IBM Plex Mono',monospace;fill:#d4d6dc}
.p-mark{font:700 17px 'IBM Plex Mono',monospace;fill:#f2f2f0}
.p-onpart{font:600 10px 'IBM Plex Mono',monospace;fill:#eef1f8}
.p-w5{stroke:#e2412e}.p-wd{stroke:#e8a317}.p-wb{stroke:#8a4fd0}.p-wsda{stroke:#3a78d8}
.p-wscl{stroke:#2f9e5b}.p-w33{stroke:#d6457f}
.p-wire{stroke-width:5;fill:none;stroke-linecap:round;stroke-linejoin:round}
.p-thin{stroke-width:2;fill:none;stroke-dasharray:5 5}
.p-j5{fill:#e2412e}.p-jd{fill:#e8a317}.p-jb{fill:#8a4fd0}.p-jsda{fill:#3a78d8}.p-jscl{fill:#2f9e5b}.p-j33{fill:#d6457f}
.p-chain{stroke:#ff8a1f;stroke-width:3;fill:none;opacity:.9}
.p-chainah{fill:#ff8a1f}
.p-num{fill:#ff8a1f}.p-numt{font:700 10px 'IBM Plex Mono',monospace;fill:#1a1206}
.p-sym{font:700 17px 'IBM Plex Mono',monospace;fill:#c2500a}
.p-ref{font:9px 'IBM Plex Mono',monospace;fill:#8d8778}
"""
LIGHT = COMMON + """
.p-bg{fill:#ffffff}
.p-wg{stroke:#17181a}.p-jg{fill:#17181a}
.p-t{font:17px 'IBM Plex Sans',Arial,sans-serif;fill:#3c4046}
.p-tb{font:600 18px 'IBM Plex Sans',Arial,sans-serif;fill:#17181a}
.p-ts{font:14px 'IBM Plex Mono',monospace;fill:#5d636a}
.p-tl{font:700 34px 'IBM Plex Sans',Arial,sans-serif;fill:#17181a}
.p-lab{font:600 13px 'IBM Plex Mono',monospace;fill:#17181a}
.p-frame{fill:none;stroke:#aab0b6;stroke-width:1.2;stroke-dasharray:7 6}
.p-cut{fill:#ffffff;stroke:#555;stroke-width:.8}
"""


# ----------------------------------------------------------------------------- SVG helpers

class Pic:
    def __init__(self, w: float, h: float, uid: str):
        self.w, self.h, self.uid, self.p = w, h, uid, []

    def add(self, s: str) -> None:
        self.p.append(s)

    def rect(self, x, y, w, h, cls, rx=0.0, extra="") -> None:
        self.add(f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" {extra}/>')

    def crect(self, cx, cy, w, h, cls, rx=0.0, extra="") -> None:
        self.rect(cx - w / 2, cy - h / 2, w, h, cls, rx, extra)

    def circle(self, x, y, r, cls) -> None:
        self.add(f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"/>')

    def text(self, x, y, s, cls="p-t", anchor="start", extra="") -> None:
        self.add(f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" {extra}>{s}</text>')

    def poly(self, pts, cls, closed=False) -> None:
        tag = "polygon" if closed else "polyline"
        self.add(f'<{tag} class="{cls}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')

    def path(self, d, cls, extra="") -> None:
        self.add(f'<path class="{cls}" d="{d}" {extra}/>')

    def pin(self, x, y, r=7.0, square=False) -> None:
        if square:
            self.crect(x, y, 2 * r, 2 * r, "p-gold", 1.5)
        else:
            self.circle(x, y, r, "p-gold")
        self.circle(x, y, r * 0.42, "p-hole")

    def render(self, style: str | None, label: str) -> str:
        st = f"<style>{style}</style>" if style else ""
        bg = f'<rect class="p-bg" width="{self.w}" height="{self.h}"/>' if style else ""
        defs = (f'<defs><marker id="pah-{self.uid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" '
                f'markerHeight="5" orient="auto"><path class="p-chainah" d="M0,0 L10,5 L0,10 z"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w:.0f} {self.h:.0f}" role="img" '
                f'aria-label="{label}">{st}{defs}{bg}' + "".join(self.p) + "</svg>")


class Wiring:
    """Collects wires, records which pins each net touches, and draws them: a later wire
    hops over an earlier one where they cross, and gets a dot where it ends on a wire of
    its own net."""
    HOP = 8.0

    def __init__(self) -> None:
        self.wires: list[tuple[str, list[tuple[float, float]]]] = []
        self.ends: dict[str, set[str]] = {}

    def at(self, net: str, ref: str, pin: str, xy: tuple[float, float]) -> tuple[float, float]:
        """Use a pin as a wire end: returns its position and notes the connection."""
        self.ends.setdefault(net, set()).add(f"{ref}.{pin}")
        return xy

    def add(self, cls: str, pts) -> None:
        self.wires.append((cls, [(float(x), float(y)) for x, y in pts]))

    @staticmethod
    def _cross(a, b, c, d):
        """Crossing point of segment a-b with c-d when one is horizontal, the other vertical,
        and they cross away from their ends."""
        for (p, q), (r, s) in (((a, b), (c, d)), ((c, d), (a, b))):
            if abs(p[1] - q[1]) < 0.01 and abs(r[0] - s[0]) < 0.01:  # p-q horizontal, r-s vertical
                if min(p[0], q[0]) + 0.5 < r[0] < max(p[0], q[0]) - 0.5 and min(r[1], s[1]) + 0.5 < p[1] < max(r[1], s[1]) - 0.5:
                    return (r[0], p[1])
        return None

    def render(self, pic: Pic) -> None:
        dots = []
        for wi, (cls, pts) in enumerate(self.wires):
            d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
            for a, b in zip(pts, pts[1:]):
                hops = []
                for wj in range(wi):
                    ocls, opts = self.wires[wj]
                    for c, e in zip(opts, opts[1:]):
                        x = self._cross(a, b, c, e)
                        if x and ocls == cls:
                            dots.append((cls, x))
                        elif x:
                            hops.append(x)
                vertical = abs(a[0] - b[0]) < 0.01
                sgn = (1 if b[1] > a[1] else -1) if vertical else (1 if b[0] > a[0] else -1)
                for hx, hy in sorted(hops, key=lambda h: (h[1] if vertical else h[0]) * sgn):
                    r = self.HOP
                    if vertical:
                        d += f" L{hx:.1f},{hy - sgn * r:.1f} A{r},{r} 0 0 {1 if sgn > 0 else 0} {hx:.1f},{hy + sgn * r:.1f}"
                    else:
                        d += f" L{hx - sgn * r:.1f},{hy:.1f} A{r},{r} 0 0 {1 if sgn > 0 else 0} {hx + sgn * r:.1f},{hy:.1f}"
                d += f" L{b[0]:.1f},{b[1]:.1f}"
            pic.path(d, f"p-wire {cls}")
            for end in (pts[0], pts[-1]):  # a wire end resting on another wire of the same net
                for wj, (ocls, opts) in enumerate(self.wires):
                    if wj != wi and ocls == cls and any(self._on(end, c, e) for c, e in zip(opts, opts[1:])):
                        dots.append((cls, end))
        for cls, (x, y) in dots:
            pic.circle(x, y, 6, cls.replace("p-w", "p-j"))

    @staticmethod
    def _on(p, a, b) -> bool:
        if abs(a[0] - b[0]) < 0.01:
            return abs(p[0] - a[0]) < 0.01 and min(a[1], b[1]) - 0.01 <= p[1] <= max(a[1], b[1]) + 0.01
        if abs(a[1] - b[1]) < 0.01:
            return abs(p[1] - a[1]) < 0.01 and min(a[0], b[0]) - 0.01 <= p[0] <= max(a[0], b[0]) + 0.01
        return False


# ----------------------------------------------------------------------------- the parts

ESP_LEFT = ["5", "6", "7", "8", "9", "10", "20", "21"]
ESP_RIGHT = ["5V", "GND", "3V3", "4", "3", "2", "1", "0"]


def esp32(pic: Pic, bx: float, by: float) -> dict:
    """ESP32-C3 SuperMini, component side up, USB-C at the top. Returns pin positions."""
    k = K
    bw, bh = 18 * k, 22.52 * k
    cx = bx + bw / 2
    pic.rect(bx, by, bw, bh, "p-pcb", 6)
    pic.rect(cx - 4.47 * k, by - 1.2 * k, 8.94 * k, 7.3 * k, "p-metal", 7)  # USB-C shell
    pic.rect(cx - 3.6 * k, by - 0.6 * k, 7.2 * k, 1.5 * k, "p-dark", 5)
    pic.add(f'<line x1="{cx - 3.2 * k:.1f}" y1="{by + 4.6 * k:.1f}" x2="{cx + 3.2 * k:.1f}" y2="{by + 4.6 * k:.1f}" stroke="#9aa0a8" stroke-width="1.2"/>')
    for sx, name in ((-1, "BOOT"), (1, "RST")):  # the two side-push buttons
        pic.crect(cx + sx * 3.1 * k, by + 9.6 * k, 2.6 * k, 3.4 * k, "p-btn", 2)
        pic.crect(cx + sx * 3.1 * k, by + 9.6 * k, 1.3 * k, 1.5 * k, "p-dark", 1)
        pic.text(cx + sx * 3.1 * k, by + 12.6 * k, name, "p-silks", "middle")
    ccy = by + 15.6 * k
    pic.add(f'<rect class="p-chip" x="{cx - 2.5 * k:.1f}" y="{ccy - 2.5 * k:.1f}" width="{5 * k:.1f}" '
            f'height="{5 * k:.1f}" transform="rotate(45 {cx:.1f} {ccy:.1f})"/>')
    pic.crect(cx, by + bh - 1.5 * k, 5.0 * k, 1.9 * k, "p-ant", 1)  # ceramic antenna
    pic.crect(cx - 2.2 * k, by + bh - 1.5 * k, 0.6 * k, 1.9 * k, "p-metal")
    pic.crect(cx + 2.2 * k, by + bh - 1.5 * k, 0.6 * k, 1.9 * k, "p-metal")
    pins = {}
    xl, xr = bx + 1.38 * k, bx + (1.38 + 15.24) * k
    for i in range(8):
        y = by + 1.48 * k + i * 2.54 * k
        pic.pin(xl, y)
        pic.pin(xr, y, square=(i == 0))
        pic.text(xl + 11, y + 4, ESP_LEFT[i], "p-onpart")
        pic.text(xr - 11, y + 4, ESP_RIGHT[i], "p-onpart", "end")
        pins["IO" + ESP_LEFT[i]] = (xl, y)
        key = ESP_RIGHT[i]
        pins[key if key in ("5V", "GND", "3V3") else "IO" + key] = (xr, y)
    return pins


def sot23_5(pic: Pic, cx: float, cy: float) -> dict:
    """SOT-23-5 turned so pins 1-2-3 face left and 5-4 face right. Drawn 4x."""
    k = KS
    bw, bh = 1.6 * k, 2.9 * k
    pins = {}
    for num, sx, dy in ((1, -1, -0.95), (2, -1, 0.0), (3, -1, 0.95), (5, 1, -0.95), (4, 1, 0.95)):
        x0 = cx + sx * bw / 2
        pic.rect(min(x0, x0 + sx * 0.6 * k), cy + dy * k - 0.2 * k, 0.6 * k, 0.4 * k, "p-metal", 1)
        pins[str(num)] = (x0 + sx * 0.6 * k, cy + dy * k)
    pic.crect(cx, cy, bw, bh, "p-chip", 3)
    pic.crect(cx, cy, bw - 9, bh - 9, "p-chipface", 2)
    pic.circle(cx - bw / 2 + 11, cy - bh / 2 + 11, 3.2, "p-dark")  # pin-1 dot
    return pins


def chip_0805(pic: Pic, cx: float, cy: float, kind: str) -> dict:
    """0805 chip part, drawn 4x. kind 'R' = thick-film resistor marked 331, 'C' = ceramic capacitor."""
    k = KS
    w, h = 2.0 * k, 1.25 * k
    pic.crect(cx, cy, w, h, "p-res" if kind == "R" else "p-mlcc", 2)
    for sx in (-1, 1):
        pic.crect(cx + sx * (w / 2 - 0.2 * k), cy, 0.4 * k, h, "p-metal", 1)
    if kind == "R":
        pic.text(cx, cy + 6, "331", "p-mark", "middle")
    return {"1": (cx - w / 2, cy), "2": (cx + w / 2, cy)}


def tact_switch(pic: Pic, cx: float, cy: float) -> dict:
    """6x6 mm tactile switch from above. Pins 6.5 mm apart across, 4.5 mm along."""
    k = K
    pins = {}
    for name, dy in (("a", -2.25), ("b", 2.25)):
        for side, sx in (("L", -1), ("R", 1)):
            px, py = cx + sx * 3.25 * k, cy + dy * k
            pic.pin(px, py, 7.5)
            pic.rect(min(cx + sx * 3.0 * k, px + sx * 2), py - 3.2, abs(px + sx * 2 - (cx + sx * 3.0 * k)), 6.4, "p-metal", 1)
            pins[name + side] = (px, py)
    pic.crect(cx, cy, 6 * k, 6 * k, "p-plastic", 3)
    pic.crect(cx, cy, 5.2 * k, 5.2 * k, "p-metal", 4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            pic.circle(cx + sx * 2.0 * k, cy + sy * 2.0 * k, 2.6, "p-dark")
    pic.circle(cx, cy, 1.75 * k, "p-plastic")
    return pins


def header4(pic: Pic, cx: float, cy: float, names: list[str]) -> dict:
    """1x4 male pin header from above: black plastic, four square gold pins."""
    k = K
    pic.crect(cx, cy, 10.16 * k, 2.54 * k, "p-plastic", 2)
    pins = {}
    for i, name in enumerate(names):
        x = cx + (i - 1.5) * 2.54 * k
        pic.crect(x, cy, 0.9 * k, 0.9 * k, "p-gold", 1)
        pins[name] = (x, cy)
    return pins


def ecap(pic: Pic, cx: float, y_top: float) -> dict:
    """Radial electrolytic capacitor seen from the side: 8 x 11.5 mm can, stripe = negative."""
    k = K
    w, h = 8 * k, 11.5 * k
    xn, xp = cx - 1.75 * k, cx + 1.75 * k  # negative lead under the stripe (left), positive right
    y0 = y_top + h
    for x, ln in ((xn, 4.2 * k), (xp, 5.4 * k)):
        pic.rect(x - 2.2, y0, 4.4, ln, "p-metal", 1)
    pic.rect(cx - w / 2, y_top, w, h, "p-can", 7)
    pic.rect(cx - w / 2 + 1, y_top + 6, 1.9 * k, h - 12, "p-stripe", 3)
    for j in range(3):
        pic.rect(cx - w / 2 + 1 + 0.45 * k, y_top + h * (0.25 + 0.25 * j) - 1.5, 1.0 * k, 3, "p-can")
    pic.text(cx + 0.9 * k, y_top + h / 2 - 4, "1000µF", "p-onpart", "middle")
    pic.text(cx + 0.9 * k, y_top + h / 2 + 10, "10V", "p-onpart", "middle")
    return {"-": (xn, y0 + 4.2 * k), "+": (xp, y0 + 5.4 * k)}


def tube_board(pic: Pic, cx: float, cy: float, tinfo: dict, lit: str) -> dict:
    """One tube board from ABOVE (the side the acrylic stands on): cutouts with the LED faces
    showing through, the silkscreen numerals, FRONT, and the four header pads at the back."""
    k = K
    r = tinfo["pcb_d"] / 2 * k
    pic.circle(cx, cy, r, "p-tpcb")
    cw, ch = tinfo["cutout"]
    for part in tinfo["parts"]:
        if not part["ref"].startswith("D"):
            continue
        x, y = cx + part["pos"][0] * k, cy - part["pos"][1] * k
        sym = tinfo["leds"][part["ref"]]["symbol"]
        on = sym == lit
        if on:
            pic.circle(x, y, 2.6 * k, "p-glow")
        pic.crect(x, y, cw * k, ch * k, "p-dark")
        pic.crect(x, y, 3.2 * k, 2.8 * k, "p-ledb", 2)
        pic.circle(x, y, 0.95 * k, "p-lit" if on else "p-lens")
        pic.text(x + math.copysign(6.35 * k, part["pos"][0]), y + 5, sym, "p-silk", "middle")
    pic.text(cx, cy + r - 2.6 * k + 4, "FRONT", "p-silk", "middle")
    pins = {}
    hdr = next(p for p in tinfo["parts"] if p["ref"] == "J1")
    names = {str(n): name for name, n in tinfo["header_pins"].items()}
    for pd in hdr["pads"]:
        x, y = cx + pd["pos"][0] * k, cy - pd["pos"][1] * k
        name = names[pd["num"]]
        pic.pin(x, y, 0.85 * k, square=(pd["num"] == "1"))
        pic.text(x, y + 16, {"DIN": "DI", "DOUT": "DO", "GND": "G"}.get(name, name), "p-silks", "middle",
                 'style="font-size:8px"')
        pins[name] = (x, y)
    return pins


def plug_inset(pic: Pic, x: float, y: float) -> None:
    """Side view: how a tube board meets its socket."""
    k = K
    cx = x + 190
    pic.text(x, y, "How a tube plugs in (side view, same scale)", "p-tb")
    y0 = y + 46
    pic.rect(cx - 110, y0, 220, 1.6 * k, "p-tpcb", 1)  # tube board
    pic.text(cx + 124, y0 + 12, "tube board, LEDs underneath", "p-ts")
    for dx in (-78, -34, 60):
        pic.rect(cx + dx, y0 + 1.6 * k, 3.2 * k, 0.9 * k, "p-ledb", 1)
    hy = y0 + 1.6 * k
    pic.rect(cx - 5.08 * k - 0, hy, 0, 0, "p-plastic")
    pic.crect(cx, hy + 1.27 * k, 10.16 * k, 2.54 * k, "p-plastic", 2)  # header plastic
    for i in range(4):
        px = cx + (i - 1.5) * 2.54 * k
        pic.rect(px - 2.9, hy + 2.54 * k, 5.8, 6.0 * k, "p-gold", 1)
    pic.text(cx + 124, hy + 1.27 * k + 5, "1×4 pin header, soldered to the tube board", "p-ts")
    sy = hy + 2.54 * k + 6.0 * k + 26  # drawn pulled apart
    pic.crect(cx, sy + 4.25 * k, 10.16 * k, 8.5 * k, "p-plastic", 2)  # socket
    for i in range(4):
        px = cx + (i - 1.5) * 2.54 * k
        pic.crect(px, sy + 5, 0.95 * k, 10, "p-dark", 1)
        pic.rect(px - 2.2, sy + 8.5 * k + 1.6 * k, 4.4, 2.2 * k, "p-metal", 1)
    pic.text(cx + 124, sy + 4.25 * k + 5, "1×4 socket, 8.5 mm tall, on the base board", "p-ts")
    pic.rect(cx - 150, sy + 8.5 * k, 300, 1.6 * k, "p-gpcb", 1)
    pic.text(cx + 164, sy + 8.5 * k + 12, "base board", "p-ts")
    ay = hy + 2.54 * k + 6.0 * k + 4
    pic.path(f"M{cx - 5.8 * k:.1f},{ay:.1f} v18 m-5,-7 l5,7 l5,-7", "p-frame", 'style="stroke-dasharray:none"')
    pic.text(cx - 6.6 * k, ay + 14, "plugs in", "p-ts", "end")


# ----------------------------------------------------------------------------- base wiring

def base_wiring(tinfo: dict, binfo: dict) -> tuple[Pic, dict]:
    W, H = 2720, 1600
    pic = Pic(W, H, "base")
    w = Wiring()
    pic.text(40, 60, "Divergence meter · what connects to what", "p-tl")
    pic.text(40, 96, "Every part is drawn to its real size and shape (9 px per mm), with its pins where they really are. "
                     "The three chip-size parts in the dashed boxes are drawn 4× larger.", "p-t")
    pic.text(40, 122, "Parts are spread out for readability. On the real base board the copper makes these connections, "
                      "so nothing here is wired by hand. Boards are shown from above.", "p-t")
    bpart = {p["ref"]: p for p in binfo["parts"]}

    def bpin(ref: str, netname: str) -> str:
        """The pad number of `ref` that sits on net `netname` on the real base board."""
        return next(pd["num"] for pd in bpart[ref]["pads"] if pd["net"] == netname)

    # --- controller parts --------------------------------------------------------------------------
    esp = esp32(pic, 249, 318)
    pic.text(330, 548, "ESP32-C3 SuperMini", "p-tb", "middle")
    pic.text(330, 568, "22.5 × 18 mm", "p-ts", "middle")
    pic.text(330, 292, "USB-C: power + programming", "p-lab", "middle")

    u2 = sot23_5(pic, 590, 530)
    pic.rect(516, 468, 148, 124, "p-frame", 8)
    pic.text(590, 614, "74AHCT1G125", "p-tb", "middle")
    pic.text(590, 632, "SOT-23-5, drawn 4×", "p-ts", "middle")
    for num, lab, anchor, dx, dy in (("1", "/OE 1", "end", -4, -9), ("2", "A 2", "end", -4, -9),
                                     ("3", "GND 3", "end", -4, -9), ("5", "5 VCC", "start", 4, 19),
                                     ("4", "4 Y", "start", 4, -9)):
        pic.text(u2[num][0] + dx, u2[num][1] + dy, lab, "p-lab", anchor)
    c3 = chip_0805(pic, 590, 420, "C")
    pic.rect(542, 392, 96, 56, "p-frame", 8)
    pic.text(590, 384, "100 nF · 0805, drawn 4×", "p-ts", "middle")
    r1 = chip_0805(pic, 802, 564.2, "R")
    pic.rect(754, 536, 96, 56, "p-frame", 8)
    pic.text(802, 524, "330 Ω", "p-tb", "middle")
    pic.text(802, 612, "0805, drawn 4×", "p-ts", "middle")

    sw = tact_switch(pic, 330, 650)
    pic.text(326, 594, "MODE button", "p-tb", "middle")
    pic.text(326, 612, "6 × 6 mm", "p-ts", "middle")
    j9 = header4(pic, 130, 740, ["SDA", "SCL", "GND", "3V3"])
    pic.text(60, 884, "Clock header (optional)", "p-tb")
    pic.text(60, 906, "seen from above: SDA · SCL · G · 3V3 (each pin is labelled", "p-ts")
    pic.text(60, 926, "on the board). For a DS3231 module on four jumper wires.", "p-ts")
    cap = ecap(pic, 590, 672)
    pic.text(556, 808, "1000 µF 10 V", "p-tb", "end")
    pic.text(556, 827, "stripe = −", "p-ts", "end")

    # --- tube boards: two rows of four ----------------------------------------------------------
    X0, DX, rows_y = 1090, 440, (560, 1190)
    r = tinfo["pcb_d"] / 2 * K
    tubes = []
    for t in range(8):
        cx, cy = X0 + (t % 4) * DX, rows_y[t // 4]
        tubes.append(tube_board(pic, cx, cy, tinfo, DISPLAY[t]))
        pic.text(cx, cy + r + 30, f"Tube {t + 1}", "p-tb", "middle")
        shown = "the decimal point" if DISPLAY[t] == "." else f"“{DISPLAY[t]}”"
        pic.text(cx, cy + r + 50, f"showing {shown}", "p-ts", "middle")

    # ============================== wires (later ones hop over earlier ones) ==============================
    GX, VX = 700.0, 736.0  # ground and 5 V trunks
    bus = [(250.0, 286.0, 322.0), (880.0, 916.0, 952.0)]  # per tube row: GND bus, 5 V bus, data level
    back_y = 846.0  # the data wire from tube 4 back to tube 5, and the controller's ground rail
    xg_last, xv_last = tubes[3]["GND"][0], tubes[3]["5V"][0]
    # ground first: everything else hops over it
    w.add("p-wg", [(GX, bus[0][0]), (GX, bus[1][0])])
    w.add("p-wg", [w.at("GND", "U1", "GND", esp["GND"]), (GX, esp["GND"][1])])
    for row in (0, 1):
        w.add("p-wg", [(GX, bus[row][0]), (xg_last, bus[row][0])])
        for t in range(4 * row, 4 * row + 4):
            p = w.at("GND", f"J{t + 1}", "3", tubes[t]["GND"])
            w.add("p-wg", [(p[0], bus[row][0]), p])
    node_x = 470.0
    w.add("p-wg", [w.at("GND", "C3", bpin("C3", "GND"), c3["1"]), (node_x, c3["1"][1]), (node_x, 652.0), (GX, 652.0)])
    w.add("p-wg", [w.at("GND", "U2", "1", u2["1"]), (node_x, u2["1"][1])])
    w.add("p-wg", [w.at("GND", "U2", "3", u2["3"]), (node_x, u2["3"][1])])
    w.add("p-wg", [w.at("GND", "J9", bpin("J9", "GND"), j9["GND"]), (j9["GND"][0], back_y), (GX, back_y)])
    w.add("p-wg", [w.at("GND", "SW1", bpin("SW1", "GND"), sw["bR"]), (sw["bR"][0], back_y)])
    w.add("p-wg", [w.at("GND", "C1", bpin("C1", "GND"), cap["-"]), (cap["-"][0], back_y)])
    # 5 V
    w.add("p-w5", [(VX, bus[0][1]), (VX, bus[1][1])])
    w.add("p-w5", [w.at("+5V", "U1", "5V", esp["5V"]), (VX, esp["5V"][1])])
    for row in (0, 1):
        w.add("p-w5", [(VX, bus[row][1]), (xv_last, bus[row][1])])
        for t in range(4 * row, 4 * row + 4):
            p = w.at("+5V", f"J{t + 1}", "2", tubes[t]["5V"])
            w.add("p-w5", [(p[0], bus[row][1]), p])
    w.add("p-w5", [w.at("+5V", "U2", "5", u2["5"]), (VX, u2["5"][1])])
    w.add("p-w5", [w.at("+5V", "C3", bpin("C3", "+5V"), c3["2"]), (676.0, c3["2"][1]), (676.0, u2["5"][1])])
    w.add("p-w5", [w.at("+5V", "C1", bpin("C1", "+5V"), cap["+"]), (cap["+"][0], 832.0), (VX, 832.0)])
    # data: GPIO4 -> level shifter -> 330 R -> tube 1 -> ... -> tube 8
    a = w.at("D_GPIO4", "U2", "2", u2["2"])
    g4 = w.at("D_GPIO4", "U1", "IO4", esp["IO4"])
    w.add("p-wd", [g4, (446.0, g4[1]), (446.0, a[1]), a])
    y4 = w.at("D_SHIFT", "U2", "4", u2["4"])
    w.add("p-wd", [y4, w.at("D_SHIFT", "R1", bpin("R1", "D_SHIFT"), r1["1"])])
    d1 = w.at("D_T1", "J1", "1", tubes[0]["DIN"])
    r1b = w.at("D_T1", "R1", bpin("R1", "D_T1"), r1["2"])
    w.add("p-wd", [r1b, (868.0, r1b[1]), (868.0, bus[0][2]), (d1[0], bus[0][2]), d1])
    for t in range(7):
        netname = f"D_T{t + 2}"
        do = w.at(netname, f"J{t + 1}", "4", tubes[t]["DOUT"])
        di = w.at(netname, f"J{t + 2}", "1", tubes[t + 1]["DIN"])
        lv = bus[t // 4][2]
        if t == 3:  # end of the first row: around the right side and back to tube 5
            w.add("p-wd", [do, (do[0], lv), (W - 60.0, lv), (W - 60.0, back_y), (di[0], back_y), di])
        else:
            w.add("p-wd", [do, (do[0], lv), (di[0], lv), di])
    end = w.at("D_END", "J8", "4", tubes[7]["DOUT"])
    w.add("p-wd", [end, (end[0], bus[1][2]), (end[0] + 46.0, bus[1][2])])
    pic.text(end[0] + 54, bus[1][2] + 5, "not connected", "p-ts")
    # mode button, clock header
    b9 = w.at("BTN", "U1", "IO9", esp["IO9"])
    sb = w.at("BTN", "SW1", bpin("SW1", "BTN"), sw["aL"])
    w.add("p-wb", [b9, (222.0, b9[1]), (222.0, sb[1]), sb])
    sda, scl = w.at("SDA", "U1", "IO5", esp["IO5"]), w.at("SCL", "U1", "IO6", esp["IO6"])
    js, jc = w.at("SDA", "J9", bpin("J9", "SDA"), j9["SDA"]), w.at("SCL", "J9", bpin("J9", "SCL"), j9["SCL"])
    w.add("p-wsda", [sda, (js[0], sda[1]), js])
    w.add("p-wscl", [scl, (jc[0], scl[1]), jc])
    v33, j33 = w.at("+3V3", "U1", "3V3", esp["3V3"]), w.at("+3V3", "J9", bpin("J9", "+3V3"), j9["3V3"])
    w.add("p-w33", [v33, (424.0, v33[1]), (424.0, 800.0), (j33[0], 800.0), j33])
    w.render(pic)

    # pins again, on top of the wire ends
    for name in ("5V", "GND", "3V3", "IO4", "IO5", "IO6", "IO9"):
        pic.pin(*esp[name], square=(name == "5V"))
    for pins in tubes:
        for name, (x, y) in pins.items():
            pic.pin(x, y, 0.85 * K, square=(name == "DIN"))
    for name in ("aL", "bR"):
        pic.pin(*sw[name], 7.5)
    for x, y in j9.values():
        pic.crect(x, y, 0.9 * K, 0.9 * K, "p-gold", 1)

    # --- inset, legend, notes ---------------------------------------------------------------------
    plug_inset(pic, 60, 990)
    leg = [("p-w5", "5 V, from the ESP32's USB-C to every tube"), ("p-wg", "Ground"),
           ("p-wd", "LED data: GPIO4 → level shifter → 330 Ω → tube 1 → … → tube 8"),
           ("p-wb", "Mode button to GPIO9"), ("p-wsda", "I²C data (SDA, GPIO5)"),
           ("p-wscl", "I²C clock (SCL, GPIO6)"), ("p-w33", "3.3 V for the clock module")]
    for i, (cls, lab) in enumerate(leg):
        y = 1364 + i * 27
        pic.path(f"M60,{y - 5} h56", f"p-wire {cls}")
        pic.text(130, y, lab, "p-ts")
    notes = ["Tube pins, seen from above with the tube's front toward you: DI · 5V · G · DO.",
             "Each tube board carries 11 LEDs in one chain. The lit LED is the numeral that tube shows in 1.048596.",
             "/OE (pin 1) tied to ground keeps the level shifter always on.",
             "The mode button's pins are joined in pairs inside the switch, so either pin of a pair can take the wire.",
             "A small arc means two wires cross without touching. A dot means they are joined."]
    for i, s_ in enumerate(notes):
        pic.text(880, 1486 + i * 24, s_, "p-ts")
    return pic, {k: sorted(v) for k, v in w.ends.items()}


# ----------------------------------------------------------------------------- tube board, solder side

def tube_assembly(tinfo: dict) -> Pic:
    k = 15.0
    R = tinfo["pcb_d"] / 2
    W, H = 1500, 960
    pic = Pic(W, H, "tube")
    cx, cy = 440, 530
    pic.text(40, 60, "Tube board · where each part goes", "p-tl")
    pic.text(40, 96, "Seen from BELOW (the side you solder), to scale at 15 px per mm. The copper already joins 5 V, "
                     "ground and the data chain: you only solder the parts on.", "p-t")
    pic.text(40, 122, "Orange arrows show the order the data runs through the LEDs.", "p-t")

    def X(x):  # bottom view: left and right swap
        return cx - x * k

    def Y(y):  # back of the tube at the top
        return cy - y * k

    pic.circle(cx, cy, R * k, "p-tpcb")
    pic.text(cx, cy + R * k + 34, "FRONT of the tube", "p-lab", "middle")
    pic.text(cx, cy - R * k - 14, "back", "p-ts", "middle")
    cw, ch = tinfo["cutout"]
    centers, hdr = {}, {}
    for part in tinfo["parts"]:
        x, y = part["pos"]
        ref = part["ref"]
        for pd in part["pads"]:
            if not ref.startswith("J"):
                pic.crect(X(pd["pos"][0]), Y(pd["pos"][1]), pd["size"][0] * k, pd["size"][1] * k, "p-gold", 2)
        if ref.startswith("D"):
            led = tinfo["leds"][ref]
            pic.crect(X(x), Y(y), cw * k, ch * k, "p-cut")
            pic.crect(X(x), Y(y), 3.2 * k, 2.8 * k, "p-ledb", 3)
            g = next(pd for pd in part["pads"] if pd["num"] == "3")  # chamfered corner = pin 3, GND
            sx = 1 if X(g["pos"][0]) > X(x) else -1
            sy = 1 if Y(g["pos"][1]) > Y(y) else -1
            ccx, ccy = X(x) + sx * 1.6 * k, Y(y) + sy * 1.4 * k
            pic.poly([(ccx, ccy), (ccx, ccy - sy * 0.6 * k), (ccx - sx * 0.6 * k, ccy)], "p-gold", closed=True)
            pic.text(X(x), Y(y) + 6, led["symbol"], "p-sym", "middle")
            pic.text(X(x) + (4.4 * k if X(x) > cx else -4.4 * k), Y(y) + 4, ref, "p-ref", "middle")
            centers[led["chain_pos"]] = (X(x), Y(y))
        elif ref.startswith("C"):
            pic.crect(X(x), Y(y), 2.0 * k, 1.25 * k, "p-mlcc", 2)
            pic.text(X(x), Y(y) + (-1.4 * k if y > 0 else 2.2 * k), f"{ref} {part['value']}", "p-onpart", "middle")
        elif ref.startswith("J"):
            xs = [X(pd["pos"][0]) for pd in part["pads"]]
            pic.rect(min(xs) - 1.27 * k, Y(y) - 1.27 * k, max(xs) - min(xs) + 2.54 * k, 2.54 * k, "p-plastic", 2)
            names = {str(n): name for name, n in tinfo["header_pins"].items()}
            for pd in part["pads"]:
                pic.crect(X(pd["pos"][0]), Y(pd["pos"][1]), 0.9 * k, 0.9 * k, "p-gold", 1)
                name = names[pd["num"]]
                pic.text(X(pd["pos"][0]), Y(y) - 1.27 * k - 9, {"DIN": "DI", "DOUT": "DO", "GND": "G"}.get(name, name),
                         "p-onpart", "middle")
                hdr[name] = (X(pd["pos"][0]), Y(pd["pos"][1]))

    def arrow(a, b, bend):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        a2, b2 = (a[0] + ux * 26, a[1] + uy * 22), (b[0] - ux * 28, b[1] - uy * 24)
        qx, qy = (a[0] + b[0]) / 2 - uy * bend, (a[1] + b[1]) / 2 + ux * bend
        pic.path(f"M{a2[0]:.1f},{a2[1]:.1f} Q{qx:.1f},{qy:.1f} {b2[0]:.1f},{b2[1]:.1f}", "p-chain",
                 f'marker-end="url(#pah-{pic.uid})"')

    order = [centers[i] for i in sorted(centers)]
    arrow(hdr["DIN"], order[0], -30)
    for a, b in zip(order, order[1:]):
        arrow(a, b, 34 if abs(a[0] - b[0]) < 1 else 26)
    arrow(order[-1], hdr["DOUT"], -30)
    for i, (x, y) in enumerate(order):
        pic.circle(x, y - 1.9 * k, 9, "p-num")
        pic.text(x, y - 1.9 * k + 3.5, str(i), "p-numt", "middle")

    nx = 900
    blocks = [("Parts on each tube board", ["11 × SK6812MINI-E LED, lens up through its cutout",
                                             "C1 10 µF and C2 100 nF, both 0805",
                                             "J1 1×4 pin header: plastic on this side,",
                                             "   pins pointing down into the socket"]),
              ("Soldering order", ["1  LEDs: drop each into its cutout from this side,",
                                   "   lens facing away from you",
                                   "2  the chamfered corner of the LED is pin 3 (ground):",
                                   "   match it to the gold corner drawn on each LED",
                                   "3  the two capacitors, then the header last"]),
              ("Reading the picture", ["Big orange figure: the numeral that LED lights",
                                       "Numbered dot: its place in the data chain",
                                       "   (firmware/divergence_meter/tube_map.h)",
                                       "Header from this side reads DO · G · 5V · DI,",
                                       "   the mirror image of the top view"])]
    y = 210
    for title, lines in blocks:
        pic.text(nx, y, title, "p-tb")
        for i, s in enumerate(lines):
            pic.text(nx, y + 28 + i * 24, s, "p-ts")
        y += 28 + len(lines) * 24 + 34
    return pic


# ----------------------------------------------------------------------------- build

def load_info() -> tuple[dict, dict]:
    return (json.loads((ROOT / "pcb" / "tube_info.json").read_text()),
            json.loads((ROOT / "pcb" / "base_info.json").read_text()))


def netlist_errors(drawn: dict, binfo: dict) -> list[str]:
    """Differences between the wires drawn and the base board's real netlist."""
    errs = []
    real = {k: sorted(v) for k, v in binfo["nets"].items()}
    for net in sorted(set(real) | set(drawn)):
        a, b = set(drawn.get(net, [])), set(real.get(net, []))
        if a != b:
            errs.append(f"{net}: drawn {sorted(a - b) or '-'} not on the board, board has {sorted(b - a) or '-'} not drawn")
    return errs


def diagrams() -> dict[str, str]:
    """Bare SVGs (no colours of their own for text and ground) for the viewer."""
    tinfo, binfo = load_info()
    base, _ = base_wiring(tinfo, binfo)
    return {"base": base.render(None, "Base wiring: ESP32-C3 SuperMini, level shifter, resistor, capacitors, "
                                      "mode button, clock header and the eight tube boards"),
            "tube": tube_assembly(tinfo).render(None, "Tube board seen from below: LEDs, capacitors and header "
                                                      "with the data chain order")}


def main() -> None:
    tinfo, binfo = load_info()
    base, drawn = base_wiring(tinfo, binfo)
    errs = netlist_errors(drawn, binfo)
    if errs:
        raise SystemExit("wiring picture does not match the base board:\n  " + "\n  ".join(errs))
    out = ROOT / "docs" / "img"
    out.mkdir(parents=True, exist_ok=True)
    for name, pic, zoom in (("wiring_base", base, "1.3"), ("assembly_tube", tube_assembly(tinfo), "1.3")):
        p = out / f"{name}.svg"
        p.write_text(pic.render(LIGHT, name))
        if shutil.which("rsvg-convert"):
            subprocess.run(["rsvg-convert", "-z", zoom, "-o", str(p.with_suffix(".png")), str(p)], check=True)
        print(f"wrote {p.relative_to(ROOT)} (+ .png)")
    print(f"wiring picture matches the base board netlist ({len(drawn)} nets)")


if __name__ == "__main__":
    main()
