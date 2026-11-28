"""Pictorial wiring diagrams: every part drawn to its real size and shape, pins where
they really are, coloured wires, small arcs where wires cross without connecting.

    uv run cad/pictorial.py   -> docs/img/wiring_base.(svg|png), docs/img/assembly_tube.(svg|png)

Sources for part geometry:
  ESP32-C3 SuperMini: 22.52 x 18 mm, 2 x 8 pins at 2.54 mm, rows 15.24 mm apart;
    pin order from the espboards.dev pinout (USB-C up, component side):
    left  = GPIO5 6 7 8 9 10 20 21, right = 5V GND 3V3 GPIO4 3 2 1 0
  74AHCT1G125 SOT-23-5: 1 /OE, 2 A, 3 GND, 4 Y, 5 VCC
  Tube board: pad positions exported by pcb/gen_tube_board.py (pcb/nixie/tube_info.json)
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# real part colours stay fixed; text / ground / page follow the theme in the viewer
COMMON = """
.p-bd{fill:#191d38;stroke:#0b0d1c;stroke-width:1.5}
.p-pcb{fill:#141518;stroke:#000;stroke-width:1.5}
.p-gold{fill:#e2b24c;stroke:#a77a1d;stroke-width:1.2}
.p-hole{fill:#6d5320}
.p-usb{fill:#cfd3d9;stroke:#868c94;stroke-width:1.5}
.p-usbin{fill:#3a3d44}
.p-chip{fill:#26282e;stroke:#0f1013;stroke-width:1}
.p-btn{fill:#ebe6da;stroke:#a9a291;stroke-width:1}
.p-hdr{fill:#232427;stroke:#050506;stroke-width:1.2}
.p-hdrhole{fill:#77797f}
.p-sot{fill:#2b2c31;stroke:#111;stroke-width:1}
.p-lead{fill:#cdd1d6;stroke:#8b9097;stroke-width:.8}
.p-res{fill:#1f2328}.p-resend{fill:#cdd1d6;stroke:#8b9097;stroke-width:.8}
.p-ecap{fill:#2c3f68;stroke:#17213a;stroke-width:1.5}.p-ecapm{fill:#b8c3d8}
.p-rtc{fill:#1c4f92;stroke:#0d2c55;stroke-width:1.5}
.p-ledb{fill:#f3efe4;stroke:#9f988a;stroke-width:1}
.p-lens{fill:#fffbea;stroke:#d6cba9;stroke-width:1;stroke-dasharray:3 2}
.p-chain{stroke:#ff8a1f;stroke-width:3;fill:none;opacity:.85}
.p-chainah{fill:#ff8a1f}
.p-num{fill:#ff8a1f}.p-numt{font:700 10px 'IBM Plex Mono',monospace;fill:#1a1206}
.p-w5{stroke:#e2412e;stroke-width:5;fill:none;stroke-linecap:round;stroke-linejoin:round}
.p-wd{stroke:#e8a317;stroke-width:5;fill:none;stroke-linecap:round;stroke-linejoin:round}
.p-wi{stroke:#3a78d8;stroke-width:4;fill:none;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:10 6}
.p-j5{fill:#e2412e}.p-jd{fill:#e8a317}
.p-tw{font:600 11px 'IBM Plex Mono',monospace;fill:#eef1f8}
.p-tws{font:9px 'IBM Plex Mono',monospace;fill:#c9cede}
.p-sym{font:700 17px 'IBM Plex Mono',monospace;fill:#d4570a}
.p-ref{font:9px 'IBM Plex Mono',monospace;fill:#6b665c}
"""
LIGHT = COMMON + """
.p-bg{fill:#ffffff}
.p-wg{stroke:#17181a;stroke-width:5;fill:none;stroke-linecap:round;stroke-linejoin:round}
.p-jg{fill:#17181a}
.p-t{font:16px 'IBM Plex Sans',Arial,sans-serif;fill:#3c4046}
.p-tb{font:600 17px 'IBM Plex Sans',Arial,sans-serif;fill:#17181a}
.p-ts{font:13px 'IBM Plex Mono',monospace;fill:#5d636a}
.p-tl{font:700 30px 'IBM Plex Sans',Arial,sans-serif;fill:#17181a}
.p-lab{font:600 12px 'IBM Plex Mono',monospace;fill:#17181a}
.p-ghost{fill:none;stroke:#9aa1a8;stroke-width:1.2;stroke-dasharray:6 5}
.p-cut{fill:#ffffff;stroke:#555;stroke-width:.8}
"""


class Pic:
    def __init__(self, w: float, h: float, uid: str):
        self.w, self.h, self.uid, self.p = w, h, uid, []

    def add(self, s: str) -> None:
        self.p.append(s)

    def rect(self, x, y, w, h, cls, rx=0, extra="") -> None:
        self.add(f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" {extra}/>')

    def circle(self, x, y, r, cls) -> None:
        self.add(f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"/>')

    def text(self, x, y, s, cls="p-t", anchor="start", extra="") -> None:
        self.add(f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" {extra}>{s}</text>')

    def poly(self, pts, cls) -> None:
        self.add(f'<polyline class="{cls}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')

    def path(self, d, cls, extra="") -> None:
        self.add(f'<path class="{cls}" d="{d}" {extra}/>')

    def dot(self, x, y, cls) -> None:
        self.circle(x, y, 6, cls)

    def wire(self, pts, cls, hops=()) -> None:
        """Orthogonal wire; `hops` = points ON a vertical or horizontal segment where it jumps
        over another wire (drawn as a small semicircle)."""
        r = 9
        d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            on = [h for h in hops if (abs(h[0] - x0) < 0.5 and abs(x1 - x0) < 0.5 and min(y0, y1) < h[1] < max(y0, y1))
                  or (abs(h[1] - y0) < 0.5 and abs(y1 - y0) < 0.5 and min(x0, x1) < h[0] < max(x0, x1))]
            if abs(x1 - x0) < 0.5:  # vertical
                sgn = 1 if y1 > y0 else -1
                for hx, hy in sorted(on, key=lambda h: h[1] * sgn):
                    d += f" L{x0:.1f},{hy - sgn * r:.1f} A{r},{r} 0 0 {1 if sgn > 0 else 0} {x0:.1f},{hy + sgn * r:.1f}"
            else:
                sgn = 1 if x1 > x0 else -1
                for hx, hy in sorted(on, key=lambda h: h[0] * sgn):
                    d += f" L{hx - sgn * r:.1f},{y0:.1f} A{r},{r} 0 0 {1 if sgn > 0 else 0} {hx + sgn * r:.1f},{y0:.1f}"
            d += f" L{x1:.1f},{y1:.1f}"
        self.path(d, cls)

    def pin(self, x, y, r=7) -> None:
        self.circle(x, y, r, "p-gold")
        self.circle(x, y, r * 0.45, "p-hole")

    def render(self, style: str | None, label: str) -> str:
        st = f"<style>{style}</style>" if style else ""
        bg = f'<rect class="p-bg" width="{self.w}" height="{self.h}"/>' if style else ""
        defs = (f'<defs><marker id="pah-{self.uid}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" '
                f'markerHeight="5" orient="auto"><path class="p-chainah" d="M0,0 L10,5 L0,10 z"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w:.0f} {self.h:.0f}" role="img" '
                f'aria-label="{label}">{st}{defs}{bg}' + "".join(self.p) + "</svg>")


# ----------------------------------------------------------------------------- base wiring

def base_wiring() -> Pic:
    k = 9.0  # px per mm for normal parts
    k3 = 27.0  # px per mm for the tiny SMD parts (drawn 3x)
    W, H = 2150, 1110
    s = Pic(W, H, "base")
    s.text(40, 56, "Divergence meter · base wiring", "p-tl")
    s.text(40, 88, "Parts drawn to their real size and shape (the two tiny SMD parts at 3×) and spaced out for readability, "
                   "not in their final PCB positions.", "p-t")
    s.text(40, 112, "Boards shown component side up. Every tube plugs into its own 4-pin socket; the base PCB "
                    "(or hand wiring) makes exactly these connections.", "p-t")
    y5, yg = 172, 930  # 5 V bus along the top, GND bus along the bottom

    # --- ESP32-C3 SuperMini --------------------------------------------------
    bx, by = 330, 300
    bw, bh = 18 * k, 22.52 * k
    s.rect(bx + bw / 2 - 4.5 * k, by - 0.8 * k, 9 * k, 7.3 * k, "p-usb", rx=10)
    s.rect(bx + bw / 2 - 3.6 * k, by + 0.3 * k, 7.2 * k, 2.2 * k, "p-usbin", rx=8)
    s.rect(bx, by, bw, bh, "p-bd", rx=12)
    s.rect(bx + bw / 2 - 4.5 * k, by - 0.8 * k, 9 * k, 7.3 * k, "p-usb", rx=10)
    s.rect(bx + bw / 2 - 3.6 * k, by + 0.6 * k, 7.2 * k, 2.4 * k, "p-usbin", rx=8)
    cx, cy = bx + bw / 2, by + 14.5 * k
    s.add(f'<rect class="p-chip" x="{cx - 2.6 * k:.1f}" y="{cy - 2.6 * k:.1f}" width="{5.2 * k:.1f}" '
          f'height="{5.2 * k:.1f}" transform="rotate(45 {cx:.1f} {cy:.1f})"/>')
    for bxx, name in ((cx - 3.1 * k, "BOOT"), (cx + 3.1 * k, "RST")):
        s.rect(bxx - 1.4 * k, by + 8.6 * k, 2.8 * k, 2.8 * k, "p-btn", rx=3)
        s.text(bxx, by + 12.6 * k, name, "p-tws", "middle")
    xl, xr = bx + 1.38 * k, bx + (1.38 + 15.24) * k
    py = [by + 1.48 * k + i * 2.54 * k for i in range(8)]
    left = ["GPIO5", "GPIO6", "GPIO7", "GPIO8", "GPIO9", "GPIO10", "GPIO20", "GPIO21"]
    right = ["5V", "GND", "3V3", "GPIO4", "GPIO3", "GPIO2", "GPIO1", "GPIO0"]
    for i in range(8):
        s.pin(xl, py[i])
        s.pin(xr, py[i])
        s.text(xl + 11, py[i] + 4, left[i].replace("GPIO", ""), "p-tw")
        s.text(xr - 11, py[i] + 4, right[i].replace("GPIO", ""), "p-tw", "end")
    s.text(cx, by + bh + 30, "ESP32-C3 SuperMini", "p-tb", "middle")
    s.text(cx - 40, by + bh + 50, "22.5 × 18 mm", "p-ts", "middle")
    s.text(cx, by - 22, "USB-C: power + programming", "p-lab", "middle")

    p5, pg, p33, p4 = (xr, py[0]), (xr, py[1]), (xr, py[2]), (xr, py[3])
    pSDA, pSCL = (xl, py[0]), (xl, py[1])
    x33, xgnd = xr + 30, xr + 48  # verticals just right of the board

    # --- level shifter (SOT-23-5 rotated: left 1 /OE, 2 A, 3 GND; right 5 VCC, 4 Y) ----
    ux, uy = 720, p4[1]
    p = 0.95 * k3
    s.rect(ux - 0.8 * k3, uy - 1.45 * k3, 1.6 * k3, 2.9 * k3, "p-sot", rx=3)
    s.circle(ux - 0.45 * k3, uy - 1.0 * k3, 3, "p-hdrhole")
    lead = lambda x, y: s.rect(x - 0.3 * k3, y - 0.2 * k3, 0.6 * k3, 0.4 * k3, "p-lead", rx=1)
    uL = {1: (ux - 1.1 * k3, uy - p), 2: (ux - 1.1 * k3, uy), 3: (ux - 1.1 * k3, uy + p)}
    uR = {5: (ux + 1.1 * k3, uy - p), 4: (ux + 1.1 * k3, uy + p)}
    for (x, y) in list(uL.values()) + list(uR.values()):
        lead(x, y)
    for n, (x, y) in uL.items():
        s.text(x - 14, y - 7, {1: "/OE 1", 2: "A 2", 3: "GND 3"}[n], "p-lab", "end")
    for n, (x, y) in uR.items():
        s.text(x + 14, y - 8, {5: "5 VCC", 4: "4 Y"}[n], "p-lab")
    s.text(ux, uy + 2.1 * k3 + 18, "74AHCT1G125", "p-tb", "middle")
    s.text(ux, uy + 2.1 * k3 + 38, "SOT-23-5, drawn 3× · 3.3 V → 5 V", "p-ts", "middle")
    s.text(ux, uy + 2.1 * k3 + 56, "+ 100 nF from VCC to GND beside it", "p-ts", "middle")

    # --- 330 R (0805, 3x) ------------------------------------------------------------
    rx0 = ux + 1.1 * k3 + 60
    ry = uR[4][1]
    s.rect(rx0, ry - 0.62 * k3, 2.0 * k3, 1.25 * k3, "p-res", rx=2)
    s.rect(rx0, ry - 0.62 * k3, 0.45 * k3, 1.25 * k3, "p-resend", rx=2)
    s.rect(rx0 + 1.55 * k3, ry - 0.62 * k3, 0.45 * k3, 1.25 * k3, "p-resend", rx=2)
    s.text(rx0 + k3, ry - 0.62 * k3 - 10, "330 Ω", "p-tb", "middle")
    s.text(rx0 + k3, ry + 0.62 * k3 + 20, "0805, 3×", "p-ts", "middle")

    # --- sockets -------------------------------------------------------------------------
    sx0, sp, sy = 1020, 118, 700
    sw, sh = 10.16 * k, 2.54 * k
    pins_dx = [1.27 * k + i * 2.54 * k for i in range(4)]  # DI 5V G DO
    spy = sy + sh / 2
    sockets = []
    for n in range(8):
        x = sx0 + n * sp
        s.rect(x, sy, sw, sh, "p-hdr", rx=2)
        for i, dx in enumerate(pins_dx):
            s.rect(x + dx - 0.45 * k, spy - 0.45 * k, 0.9 * k, 0.9 * k, "p-hdrhole")
        s.text(x + pins_dx[0], sy - 12, "DI", "p-lab", "middle")
        s.text(x + pins_dx[1] + 4, sy - 12, "5V", "p-lab")
        s.text(x + pins_dx[2] + 8, sy - 12, "G", "p-lab", "middle")
        s.text(x + pins_dx[3] + 4, sy - 12, "DO", "p-lab", "middle")
        s.text(x - 2, sy + sh + 26, f"tube {n + 1}", "p-tb")
        sockets.append([(x + dx, spy) for dx in pins_dx])
    for i, t in enumerate(["tube 1 = leftmost tube", "sockets: 1×4 female headers,", "2.54 mm; tube pins plug in", "from above"]):
        s.text(sx0 - 250, spy + 60 + i * 20, t, "p-ts")

    # --- 1000 uF bulk cap (radial 8 mm, top view) at the end of the buses ---------------
    ecx, ecy = sx0 + 8 * sp + 60, 520
    s.circle(ecx, ecy, 4 * k, "p-ecap")
    s.path(f"M{ecx + 1.8 * k:.1f},{ecy - 3.55 * k:.1f} A{4 * k},{4 * k} 0 0 1 {ecx + 1.8 * k:.1f},{ecy + 3.55 * k:.1f} "
           f"L{ecx + 2.4 * k:.1f},{ecy + 3.2 * k:.1f} A{4 * k - 6},{4 * k - 6} 0 0 0 {ecx + 2.4 * k:.1f},{ecy - 3.2 * k:.1f} Z",
           "p-ecapm")
    s.text(ecx - 4 * k - 14, ecy - 2, "1000 µF 10 V", "p-tb", "end")
    s.text(ecx - 4 * k - 14, ecy + 18, "stripe = −", "p-ts", "end")
    cplus, cminus = (ecx - 1.0 * k, ecy - 4 * k), (ecx + 0.0 * k, ecy + 4 * k)

    # --- optional DS3231 module (ZS-042, header turned to the top) --------------------------
    mx, my, mw, mh = 70, 640, 38 * k, 22 * k
    s.add(f'<g opacity="0.85"><rect class="p-rtc" x="{mx}" y="{my}" width="{mw:.1f}" height="{mh:.1f}" rx="8"/>')
    s.circle(mx + mw - 11 * k, my + 11 * k, 9.5 * k, "p-chip")
    s.text(mx + mw - 11 * k, my + 11 * k + 4, "CR2032", "p-tws", "middle")
    s.rect(mx + 6 * k, my + 7 * k, 7 * k, 5 * k, "p-chip", rx=2)
    s.text(mx + 9.5 * k, my + 10 * k, "DS3231", "p-tws", "middle")
    rtc_names = ["GND", "VCC", "SDA", "SCL", "SQW", "32K"]
    rtc = {}
    for i, nm in enumerate(rtc_names):
        x = mx + 3 * k + i * 2.54 * k
        s.pin(x, my + 2.2 * k, 6)
        s.text(x, my + 6 * k, nm, "p-tws", "middle")
        rtc[nm] = (x, my + 2.2 * k)
    s.add("</g>")
    s.text(mx, my + mh + 26, "DS3231 RTC module (optional)", "p-tb")
    s.text(mx, my + mh + 46, "keeps time without Wi-Fi · 38 × 22 mm", "p-ts")

    # ===================================== wires =====================================
    # 5 V bus
    s.wire([(p5[0], p5[1]), (p5[0] + 66, p5[1]), (p5[0] + 66, y5), (ecx + 60, y5)], "p-w5")
    # GND bus
    s.wire([(40, yg), (ecx + 60, yg)], "p-wg")
    # ESP32 GND -> bus (hops over 3V3 and GPIO4 rows' wires)
    s.wire([pg, (xgnd, pg[1]), (xgnd, yg)], "p-wg", hops=[(xgnd, p4[1])])
    s.dot(xgnd, yg, "p-jg")
    # 3V3 -> RTC VCC (dashed, optional)
    s.wire([p33, (x33, p33[1]), (x33, my - 60), (rtc["VCC"][0], my - 60), rtc["VCC"]], "p-wi",
           hops=[(rtc["SDA"][0], my - 60), (rtc["SCL"][0], my - 60)])
    # I2C
    s.wire([pSDA, (rtc["SDA"][0], pSDA[1]), rtc["SDA"]], "p-wi")
    s.wire([pSCL, (rtc["SCL"][0], pSCL[1]), rtc["SCL"]], "p-wi")
    s.wire([rtc["GND"], (rtc["GND"][0], my - 30), (52, my - 30), (52, yg)], "p-wg")
    s.dot(52, yg, "p-jg")
    # data: GPIO4 -> A (hops over the 3V3 drop)
    s.wire([p4, uL[2]], "p-wd", hops=[(x33, p4[1])])
    # /OE and GND of the shifter -> GND bus
    xog = uL[1][0] - 130
    s.wire([uL[1], (xog, uL[1][1]), (xog, yg)], "p-wg", hops=[(xog, uL[2][1])])
    s.wire([uL[3], (xog, uL[3][1])], "p-wg")
    s.dot(xog, uL[3][1], "p-jg")
    s.dot(xog, yg, "p-jg")
    # VCC -> 5 V bus
    s.wire([uR[5], (uR[5][0] + 26, uR[5][1]), (uR[5][0] + 26, y5)], "p-w5")
    s.dot(uR[5][0] + 26, y5, "p-j5")
    # Y -> R -> tube 1 DI
    s.wire([uR[4], (rx0, ry)], "p-wd")
    xr2 = rx0 + 2 * k3
    s.wire([(xr2, ry), (sx0 - 40, ry), (sx0 - 40, spy), sockets[0][0]], "p-wd")
    # sockets: 5 V from the top bus, GND from the bottom bus, data hops DO -> next DI
    for n, pins in enumerate(sockets):
        s.wire([(pins[1][0], y5), pins[1]], "p-w5")
        s.dot(pins[1][0], y5, "p-j5")
        s.wire([(pins[2][0], yg), pins[2]], "p-wg")
        s.dot(pins[2][0], yg, "p-jg")
        if n < 7:
            s.wire([pins[3], sockets[n + 1][0]], "p-wd")
    lx = sockets[7][3][0]
    s.text(lx + 10, spy + 34, "not connected", "p-ts")
    # bulk cap to both buses
    s.wire([(cplus[0], y5), cplus], "p-w5")
    s.dot(cplus[0], y5, "p-j5")
    s.wire([(cminus[0], yg), cminus], "p-wg")
    s.dot(cminus[0], yg, "p-jg")
    # pins as drawn on top of wire ends
    for pt in [p5, pg, p33, p4, pSDA, pSCL]:
        s.pin(*pt)
    for x, y in rtc.values():
        s.pin(x, y, 6)

    # --- legend / notes ------------------------------------------------------------------
    leg = [("p-w5", "5 V (from the ESP32's USB-C) → every socket, shifter VCC"),
           ("p-wg", "Ground (shared by everything)"),
           ("p-wd", "LED data: GPIO4 → shifter → 330 Ω → tube 1 → … → tube 8"),
           ("p-wi", "I²C + 3.3 V to the optional RTC (GPIO5 = SDA, GPIO6 = SCL)")]
    for i, (cls, lab) in enumerate(leg):
        y = yg + 60 + i * 24
        s.poly([(40, y - 5), (100, y - 5)], cls)
        s.text(114, y, lab, "p-ts")
    notes = ["Socket pins as seen from above, tube front toward you: DI · 5V · G · DO",
             "/OE (pin 1) to ground keeps the shifter always on",
             "Small arc = wires cross without connecting",
             "Firmware: DATA_PIN 4; the BOOT button (GPIO9) cycles modes"]
    for i, t in enumerate(notes):
        s.text(1150, yg + 60 + i * 24, t, "p-ts")
    return s


# ----------------------------------------------------------------------------- tube board

def tube_assembly(info: dict) -> Pic:
    k = 15.0
    R = info["pcb_d"] / 2
    W, H = 1320, 820
    s = Pic(W, H, "tube")
    cx, cy = 430, 430
    s.text(40, 56, "Tube board · where each part goes", "p-tl")
    s.text(40, 88, "Seen from BELOW (the side you solder), drawn to scale at 15 px/mm. The copper traces already "
                   "join 5 V, GND and the data chain:", "p-t")
    s.text(40, 110, "you only solder the parts. Orange arrows show the order the data runs through the LEDs.", "p-t")

    def X(x):  # bottom view: mirror left/right
        return cx - x * k

    def Y(y):  # back of the tube at the top
        return cy - y * k

    s.circle(cx, cy, R * k, "p-pcb")
    s.text(cx, cy + R * k + 30, "FRONT of the tube (viewer side)", "p-lab", "middle")
    s.text(cx, cy - R * k - 16, "back", "p-ts", "middle")
    cw, ch = info["cutout"]
    parts = {p["ref"]: p for p in info["parts"]}
    leds = info["leds"]
    centers = {}
    for ref, p in parts.items():
        x, y = p["pos"]
        if ref.startswith("D"):
            s.rect(X(x) - cw / 2 * k, Y(y) - ch / 2 * k, cw * k, ch * k, "p-cut")
            for pd in p["pads"]:
                px, py = pd["pos"]
                w, h = pd["size"]
                s.rect(X(px) - w / 2 * k, Y(py) - h / 2 * k, w * k, h * k, "p-gold", rx=2)
            s.rect(X(x) - 1.6 * k, Y(y) - 1.4 * k, 3.2 * k, 2.8 * k, "p-ledb", rx=3)
            s.circle(X(x), Y(y), 0.9 * k, "p-lens")
            # chamfer = pin 3 (GND) corner
            g = next(pd for pd in p["pads"] if pd["num"] == "3")
            sx = 1 if X(g["pos"][0]) > X(x) else -1
            sy = 1 if Y(g["pos"][1]) > Y(y) else -1
            ccx, ccy = X(x) + sx * 1.6 * k, Y(y) + sy * 1.4 * k
            s.path(f"M{ccx:.1f},{ccy - sy * 0.55 * k:.1f} L{ccx - sx * 0.55 * k:.1f},{ccy:.1f}", "p-gold")
            info_led = leds[ref]
            sym = info_led["symbol"]
            s.text(X(x), Y(y) + 6, "·" if sym == "." else sym, "p-sym", "middle")
            s.text(X(x) - 1.55 * k, Y(y) - 1.6 * k, ref, "p-ref")
            centers[info_led["chain_pos"]] = (X(x), Y(y))
        elif ref.startswith("C"):
            for pd in p["pads"]:
                px, py = pd["pos"]
                w, h = pd["size"]
                s.rect(X(px) - w / 2 * k, Y(py) - h / 2 * k, w * k, h * k, "p-gold", rx=2)
            s.rect(X(x) - 1.0 * k, Y(y) - 0.62 * k, 2.0 * k, 1.25 * k, "p-res", rx=2)
            ly = Y(y) - 1.2 * k if y > 0 else Y(y) + 2.1 * k  # label on the side away from the LEDs
            s.text(X(x), ly, f"{ref} {p['value']}", "p-tw", "middle")
        elif ref.startswith("J"):
            xs = [X(pd["pos"][0]) for pd in p["pads"]]
            s.rect(min(xs) - 1.27 * k, Y(y) - 1.27 * k, max(xs) - min(xs) + 2.54 * k, 2.54 * k, "p-hdr", rx=2)
            for pd in p["pads"]:
                s.pin(X(pd["pos"][0]), Y(pd["pos"][1]), 9)
            names = {str(v): n for n, v in info["header_pins"].items()}
            for pd in p["pads"]:
                s.text(X(pd["pos"][0]), Y(y) - 1.27 * k - 10, names[pd["num"]], "p-tw", "middle")
            hdr = {names[pd["num"]]: (X(pd["pos"][0]), Y(pd["pos"][1])) for pd in p["pads"]}
    # data chain arrows
    def arrow(a, b, bend=0.0):
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L
        a2 = (a[0] + ux * 26, a[1] + uy * 22)
        b2 = (b[0] - ux * 26, b[1] - uy * 22)
        qx, qy = mx - uy * bend, my + ux * bend
        s.path(f"M{a2[0]:.1f},{a2[1]:.1f} Q{qx:.1f},{qy:.1f} {b2[0]:.1f},{b2[1]:.1f}", "p-chain",
               f'marker-end="url(#pah-{s.uid})"')
    order = [centers[i] for i in sorted(centers)]
    arrow(hdr["DIN"], order[0], -90)
    for i in range(len(order) - 1):
        arrow(order[i], order[i + 1], 18)
    arrow(order[-1], hdr["DOUT"], 30)
    for i, (x, y) in enumerate(order):
        s.circle(x + 1.9 * k, y - 1.3 * k, 9, "p-num")
        s.text(x + 1.9 * k, y - 1.3 * k + 3.5, str(i), "p-numt", "middle")

    # --- side notes ----------------------------------------------------------------------
    nx = 840
    s.text(nx, 170, "Parts (per tube)", "p-tb")
    rows = ["11 × SK6812MINI-E, lens up through the cutout",
            "C1 10 µF + C2 100 nF, 0805",
            "J1 1×4 pin header: plastic on this side,",
            "   pins pointing down into the socket"]
    for i, t in enumerate(rows):
        s.text(nx, 196 + i * 22, t, "p-ts")
    s.text(nx, 312, "Soldering order", "p-tb")
    rows = ["1  LEDs: drop each into its cutout from",
            "   this side, lens facing away from you",
            "2  match the chamfered corner (pin 3, GND)",
            "   to the gold mark drawn on each LED",
            "3  caps, then the header last"]
    for i, t in enumerate(rows):
        s.text(nx, 338 + i * 22, t, "p-ts")
    s.text(nx, 476, "Big orange figure = the panel", "p-tb")
    s.text(nx, 500, "that LED lights (front → back:", "p-ts")
    s.text(nx, 522, "· 1 7 4 2 3 5 9 6 0 8)", "p-ts")
    s.text(nx, 560, "Numbered dots = position in the", "p-ts")
    s.text(nx, 582, "data chain (firmware/tube_map.h)", "p-ts")
    s.text(nx, 620, "Header, seen from this side:", "p-ts")
    s.text(nx, 642, "DO · G · 5V · DI (mirror of the top)", "p-ts")
    return s


def diagrams() -> dict[str, str]:
    info = json.loads((ROOT / "pcb" / "nixie" / "tube_info.json").read_text())
    return {
        "base": base_wiring().render(None, "Base wiring: ESP32-C3 SuperMini, level shifter, resistor, 8 tube sockets, bulk capacitor, optional RTC"),
        "tube": tube_assembly(info).render(None, "Tube board seen from below: LED, capacitor and header positions with the data chain order"),
    }


def main() -> None:
    info = json.loads((ROOT / "pcb" / "nixie" / "tube_info.json").read_text())
    out = ROOT / "docs" / "img"
    for name, pic in (("wiring_base", base_wiring()), ("assembly_tube", tube_assembly(info))):
        p = out / f"{name}.svg"
        p.write_text(pic.render(LIGHT, name))
        if shutil.which("rsvg-convert"):
            subprocess.run(["rsvg-convert", "-z", "1.25", "-o", str(p.with_suffix(".png")), str(p)], check=True)
        print(f"wrote {p.relative_to(ROOT)} (+ .png)")


if __name__ == "__main__":
    main()
