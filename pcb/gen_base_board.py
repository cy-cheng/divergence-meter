#!/usr/bin/env python3
"""Base board: the PCB all 8 tubes plug into (replaces every loose wire in the base).

    python3 pcb/gen_base_board.py --variant nixie        # system python (KiCad pcbnew)

Top side    : 8 x 1x4 female sockets (DI 5V G DO, 39 mm apart), 74AHCT1G125 level shifter,
              330 R, 100 nF, a tall 6x6 tactile switch (mode / BOOT, pokes through the case lid)
Bottom side : ESP32-C3 SuperMini (USB-C at the left board edge), 1000 uF bulk cap, RTC header
Copper      : top = +5 V fill, bottom = GND fill, a handful of signal tracks
Coordinates : X along the meter (tube t centre at X = (t - 3.5) * pitch), Y = back, top view.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import pcbnew as P

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_tube_board as T  # noqa: E402  (shared footprints, rules, helpers)
from gen_tube_board import K, MM, V, dpos, track, via, text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

BOARD_HALF_X = 170.0
BOARD_HALF_Y = 22.0
SOCKET_Y = None  # from variants (tube PCB header row)
MOUNT_HOLES = [(-166, -17), (-166, 17), (-5, -17), (-5, 17), (5, -17), (5, 17), (166, -17), (166, 17)]

ESP_LEFT = ["IO5", "IO6", "IO7", "IO8", "IO9", "IO10", "IO20", "IO21"]  # top view, USB up, top->bottom
ESP_RIGHT = ["5V", "GND", "3V3", "IO4", "IO3", "IO2", "IO1", "IO0"]


# ----------------------------------------------------------------------------- footprints

def fp_socket(board, ref):
    fp = T._fp(board, "PinSocket_1x04_P2.54_Vertical", ref, "1x4 female 2.54")
    for k in range(4):
        T._pad(fp, k + 1, -3.81 + k * 2.54, 0, 1.7, 1.7, kind="pth",
               shape=P.PAD_SHAPE_RECT if k == 0 else P.PAD_SHAPE_CIRCLE, drill=1.0)
    T._rect(fp, P.F_SilkS, -5.08, -1.27, 5.08, 1.27, w=0.12)
    T._rect(fp, P.F_CrtYd, -5.4, -1.6, 5.4, 1.6)
    return fp


def fp_supermini(board, ref):
    """Top view of the module, USB-C toward -y. Pads named after the pins."""
    fp = T._fp(board, "ESP32-C3_SuperMini_THT", ref, "ESP32-C3 SuperMini")
    y0 = -(22.52 / 2 - 1.48)
    for k in range(8):
        y = y0 + k * 2.54
        T._pad(fp, ESP_LEFT[k], -7.62, y, 1.7, 1.7, kind="pth", shape=P.PAD_SHAPE_CIRCLE, drill=1.0)
        T._pad(fp, ESP_RIGHT[k], 7.62, y, 1.7, 1.7, kind="pth",
               shape=P.PAD_SHAPE_RECT if k == 0 else P.PAD_SHAPE_CIRCLE, drill=1.0)
    T._rect(fp, P.F_Fab, -9, -11.26, 9, 11.26, w=0.1)
    T._rect(fp, P.F_Fab, -4.5, -12.0, 4.5, -4.7, w=0.1)  # USB-C receptacle
    T._rect(fp, P.F_SilkS, -9.1, -11.36, 9.1, 11.36, w=0.12)
    T._rect(fp, P.F_CrtYd, -9.3, -12.3, 9.3, 11.6)
    return fp


def fp_sot23_5(board, ref, value):
    fp = T._fp(board, "SOT-23-5_HandSolder", ref, value)
    for num, (x, y) in {1: (-0.95, 1.2), 2: (0, 1.2), 3: (0.95, 1.2), 4: (0.95, -1.2), 5: (-0.95, -1.2)}.items():
        T._pad(fp, num, x, y, 0.6, 1.25)
    T._rect(fp, P.F_Fab, -1.45, -0.8, 1.45, 0.8, w=0.1)
    T._line(fp, P.F_SilkS, -1.6, 1.9, -1.0, 1.9, w=0.12)  # pin-1 mark
    T._rect(fp, P.F_CrtYd, -1.8, -2.05, 1.8, 2.05)
    return fp


def fp_cp_radial(board, ref, value):
    fp = T._fp(board, "CP_Radial_D8.0mm_P3.50mm", ref, value)
    T._pad(fp, 1, -1.75, 0, 1.6, 1.6, kind="pth", shape=P.PAD_SHAPE_RECT, drill=0.8)
    T._pad(fp, 2, 1.75, 0, 1.6, 1.6, kind="pth", shape=P.PAD_SHAPE_CIRCLE, drill=0.8)
    s = P.PCB_SHAPE(fp)
    s.SetShape(P.SHAPE_T_CIRCLE)
    s.SetLayer(P.F_SilkS)
    s.SetCenter(V(0, 0))
    s.SetEnd(V(4.1, 0))
    s.SetWidth(MM(0.12))
    fp.Add(s)
    T._line(fp, P.F_SilkS, -3.4, -2.6, -2.4, -2.6)  # "+"
    T._line(fp, P.F_SilkS, -2.9, -3.1, -2.9, -2.1)
    T._rect(fp, P.F_CrtYd, -4.3, -4.3, 4.3, 4.3)
    return fp


def fp_tact6(board, ref):
    fp = T._fp(board, "SW_Tactile_6x6_THT", ref, "6x6 tactile, 13 mm tall")
    for num, (x, y) in {1: (-3.25, -2.25), 1.5: (3.25, -2.25), 2: (-3.25, 2.25), 2.5: (3.25, 2.25)}.items():
        T._pad(fp, str(int(num)), x, y, 1.8, 1.8, kind="pth", shape=P.PAD_SHAPE_CIRCLE, drill=1.0)
    T._rect(fp, P.F_SilkS, -3.1, -3.1, 3.1, 3.1, w=0.12)
    T._rect(fp, P.F_CrtYd, -4.4, -3.4, 4.4, 3.4)
    return fp


def fp_mount(board, ref):
    fp = T._fp(board, "MountingHole_3.2mm_M3", ref, "M3")
    T._pad(fp, "", 0, 0, 3.2, 3.2, kind="npth", shape=P.PAD_SHAPE_CIRCLE, drill=3.2)
    s = P.PCB_SHAPE(fp)
    s.SetShape(P.SHAPE_T_CIRCLE)
    s.SetLayer(P.F_CrtYd)
    s.SetCenter(V(0, 0))
    s.SetEnd(V(3.2, 0))
    s.SetWidth(MM(0.05))
    fp.Add(s)
    return fp


# ----------------------------------------------------------------------------- board

def build(v: dict):
    d = v["derived"]
    pitch = d["tube_pitch"]
    sy = d["header_y"]
    hx = d["header_x"]
    board = P.BOARD()
    T.setup_rules(board)
    # outline: rounded rectangle
    r = 3.0
    X0, X1, Y0, Y1 = -BOARD_HALF_X, BOARD_HALF_X, -BOARD_HALF_Y, BOARD_HALF_Y
    for a, b in (((X0 + r, Y0), (X1 - r, Y0)), ((X1, Y0 + r), (X1, Y1 - r)),
                 ((X1 - r, Y1), (X0 + r, Y1)), ((X0, Y1 - r), (X0, Y0 + r))):
        s = P.PCB_SHAPE(board)
        s.SetShape(P.SHAPE_T_SEGMENT)
        s.SetLayer(P.Edge_Cuts)
        s.SetStart(K(*a))
        s.SetEnd(K(*b))
        s.SetWidth(MM(0.05))
        board.Add(s)
    for (cx, cy), a0 in (((X1 - r, Y0 + r), -90), ((X1 - r, Y1 - r), 0), ((X0 + r, Y1 - r), 90), ((X0 + r, Y0 + r), 180)):
        s = P.PCB_SHAPE(board)
        s.SetShape(P.SHAPE_T_ARC)
        s.SetLayer(P.Edge_Cuts)
        s.SetWidth(MM(0.05))
        pt = lambda ang: K(cx + r * math.cos(math.radians(ang)), cy + r * math.sin(math.radians(ang)))
        s.SetArcGeometry(pt(a0), pt(a0 + 45), pt(a0 + 90))
        board.Add(s)

    nets = {}

    def net(name):
        if name not in nets:
            ni = P.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    V5, GND = net("+5V"), net("GND")

    def place(fp, x, y, rot=0, bottom=False):
        fp.SetPosition(K(x, y))
        board.Add(fp)
        if bottom:
            fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        return fp

    def pp(fp, num):
        return dpos(fp.FindPadByNumber(str(num)))

    def setnet(fp, num, n):
        fp.FindPadByNumber(str(num)).SetNet(n)

    # --- sockets -----------------------------------------------------------------
    socks = []
    for t in range(8):
        fp = place(fp_socket(board, f"J{t + 1}"), (t - 3.5) * pitch, sy)
        socks.append(fp)
        setnet(fp, 2, V5)
        setnet(fp, 3, GND)
    # --- ESP32-C3 SuperMini on the bottom, USB-C at the left edge ---------------------
    esp = None
    for rot in (90, 270, 0, 180):
        cand = fp_supermini(board, "U1")
        place(cand, X0 + 11.26, 0.0, rot, bottom=True)
        x5, xi0 = pp(cand, "5V")[0], pp(cand, "IO0")[0]
        if x5 < xi0 - 10:  # USB end (row k=0) is at the left edge
            esp = cand
            break
        board.Remove(cand)
    assert esp is not None
    setnet(esp, "5V", V5)
    setnet(esp, "GND", GND)
    # --- level shifter + R + C on top, in front of the module (rot 180: A on the back row) ----
    io4 = pp(esp, "IO4")
    u2 = place(fp_sot23_5(board, "U2", "74AHCT1G125"), -147.0, -12.0, rot=180)
    r1 = place(T.fp_c0805(board, "R1", "330R"), -141.0, -14.8)
    c3 = place(T.fp_c0805(board, "C3", "100nF"), -146.0, -16.6)
    # --- bulk cap + RTC header (bottom), mode button (top, outside tube 1's cap) -----------
    c1 = place(fp_cp_radial(board, "C1", "1000uF 10V"), -118.0, -12.0, bottom=True)
    j9 = place(T.fp_header(board, "J9"), -151.0, 17.5, bottom=True)  # RTC: SDA SCL GND 3V3
    sw = place(fp_tact6(board, "SW1"), -157.8, -15.0)
    holes = [place(fp_mount(board, f"H{i + 1}"), x, y) for i, (x, y) in enumerate(MOUNT_HOLES)]

    # --- nets ------------------------------------------------------------------------------
    setnet(u2, 5, V5)
    setnet(u2, 1, GND)
    setnet(u2, 3, GND)
    for fp_, n1, n2 in ((c3, V5, GND), (c1, V5, GND)):
        p1, p2 = pp(fp_, 1), pp(fp_, 2)
        setnet(fp_, 1, n1)
        setnet(fp_, 2, n2)
    for p_, n in (("IO4", "D_GPIO4"), ("IO9", "BTN"), ("3V3", "+3V3"), ("IO5", "SDA"), ("IO6", "SCL")):
        setnet(esp, p_, net(n))
    setnet(u2, 2, net("D_GPIO4"))
    setnet(u2, 4, net("D_SHIFT"))
    setnet(r1, 1, net("D_SHIFT"))
    setnet(r1, 2, net("D_T1"))
    setnet(socks[0], 1, net("D_T1"))
    for t in range(7):
        n = net(f"D_T{t + 2}")
        setnet(socks[t], 4, n)
        setnet(socks[t + 1], 1, n)
    setnet(socks[7], 4, net("D_END"))
    setnet(sw, 1, net("BTN"))
    setnet(sw, 2, GND)
    # assign by physical position (left -> right in the top view): SDA, SCL, GND, 3V3
    j9_order = sorted((pp(j9, n)[0], n) for n in (1, 2, 3, 4))
    j9_pin = {}
    for (_, num), name, n in zip(j9_order, ("SDA", "SCL", "GND", "3V3"),
                                 (net("SDA"), net("SCL"), GND, net("+3V3"))):
        setnet(j9, num, n)
        j9_pin[name] = num

    F, B = P.F_Cu, P.B_Cu
    # --- tracks (top = +5 V fill, so signal tracks just cut it) ------------------------------
    # GPIO4 -> shifter A (pin 2, back row): drop below the module's pin row, run right, come down
    a2 = pp(u2, 2)
    yA = a2[1] + 1.3
    track(board, F, [io4, (io4[0], yA), (a2[0], yA), a2], net("D_GPIO4"))
    # shifter /OE (pin 1) -> via; GND (pin 3) -> via to the bottom GND fill
    p1 = pp(u2, 1)
    via(board, p1[0], p1[1] + 1.8, GND)
    track(board, F, [p1, (p1[0], p1[1] + 1.8)], GND)
    p3 = pp(u2, 3)
    via(board, p3[0] - 1.5, p3[1], GND)
    track(board, F, [p3, (p3[0] - 1.5, p3[1])], GND)
    c3g = pp(c3, 2)
    via(board, c3g[0] + 1.4, c3g[1], GND)
    track(board, F, [c3g, (c3g[0] + 1.4, c3g[1])], GND)
    # shifter Y (pin 4) -> 330 R -> tube 1 DI
    y4, r1a, r1b = pp(u2, 4), pp(r1, 1), pp(r1, 2)
    track(board, F, [y4, (y4[0], r1a[1]), r1a], net("D_SHIFT"))
    di1 = pp(socks[0], 1)
    xu = r1b[0] + 1.5
    track(board, F, [r1b, (xu, r1b[1]), (xu, di1[1] - 2.6), (di1[0], di1[1] - 2.6), di1], net("D_T1"))
    # DO -> next DI straight along the socket row
    for t in range(7):
        track(board, F, [pp(socks[t], 4), pp(socks[t + 1], 1)], socks[t].FindPadByNumber("4").GetNet())
    # mode button: GPIO9 -> through the gap between the 3V3 and IO4 pins -> SW1 (top layer)
    io9, s1 = pp(esp, "IO9"), pp(sw, 1)
    xg = (pp(esp, "3V3")[0] + io4[0]) / 2
    track(board, F, [io9, (io9[0], 4.0), (xg, 4.0), (xg, s1[1] + 1.2), (s1[0], s1[1] + 1.2), s1], net("BTN"))
    # RTC header on the bottom: SDA / SCL from the back pin row, 3V3 under the module
    sda, scl, v33 = pp(esp, "IO5"), pp(esp, "IO6"), pp(esp, "3V3")
    j1, j2, j4 = pp(j9, j9_pin["SDA"]), pp(j9, j9_pin["SCL"]), pp(j9, j9_pin["3V3"])
    track(board, B, [sda, (sda[0], 13.6), (j1[0], 13.6), j1], net("SDA"))
    track(board, B, [scl, (scl[0], 11.9), (j2[0], 11.9), j2], net("SCL"))
    track(board, B, [v33, (v33[0], 0.0), (j4[0], 0.0), j4], net("+3V3"))

    # --- fills -------------------------------------------------------------------------------
    for layer, n in ((F, V5), (B, GND)):
        z = P.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(n)
        z.SetPadConnection(P.ZONE_CONNECTION_THERMAL)
        z.SetLocalClearance(MM(0.25))
        z.SetMinThickness(MM(0.25))
        z.SetThermalReliefGap(MM(0.3))
        z.SetThermalReliefSpokeWidth(MM(0.45))
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((X0 - 1, Y0 - 1), (X1 + 1, Y0 - 1), (X1 + 1, Y1 + 1), (X0 - 1, Y1 + 1)):
            ol.Append(K(x, y))
        board.Add(z)

    # --- silkscreen ---------------------------------------------------------------------------
    for t, fp in enumerate(socks):
        x = (t - 3.5) * pitch
        text(board, P.F_SilkS, x, sy + 2.6, "DI 5V G DO", 0.9)
        text(board, P.F_SilkS, x, -6.0, f"TUBE {t + 1}", 1.6)
    text(board, P.F_SilkS, 120.0, -15.5, "DIVERGENCE METER · BASE v0.1", 1.2)
    text(board, P.F_SilkS, -157.8, -10.6, "MODE", 1.0)
    text(board, P.B_SilkS, -151.0, 20.4, "RTC: SDA SCL G 3V3", 0.9, mirror=True)
    text(board, P.B_SilkS, -140.0, 4.0, "ESP32-C3 SuperMini here, parts side DOWN, USB-C at the edge", 0.9, mirror=True)

    return board, {"esp_rot": esp.GetOrientationDegrees(), "board": [2 * BOARD_HALF_X, 2 * BOARD_HALF_Y],
                   "button": list(dpos(sw)),
                   "holes": MOUNT_HOLES, "sockets": [[(t - 3.5) * pitch + x, sy] for t in range(8) for x in hx]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="nixie")
    a = ap.parse_args()
    data = json.loads((ROOT / "build" / "variants.json").read_text())
    v = next(x for x in data["variants"] if x["id"] == a.variant)
    out = ROOT / "pcb" / v["id"]
    out.mkdir(parents=True, exist_ok=True)
    board, info = build(v)
    T.fill(board)
    path = out / "base.kicad_pcb"
    P.SaveBoard(str(path), board)
    T.write_project(path)
    (out / "base_info.json").write_text(json.dumps(info, indent=1))
    print(f"base  -> {path.relative_to(ROOT)}  DRC: {T.drc(path)}")


if __name__ == "__main__":
    main()
