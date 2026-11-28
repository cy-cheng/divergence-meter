#!/usr/bin/env python3
"""Base board: the PCB all 8 tubes plug into. It replaces every loose wire in the base.

    python3 pcb/gen_base_board.py        (system python: needs KiCad's pcbnew)

Writes pcb/base.kicad_pcb and pcb/base_info.json, then runs `kicad-cli pcb drc`.

Top side    : 8 x 1x4 female sockets (DI 5V G DO), 74AHCT1G125 level shifter + 330 R + 100 nF,
              a tall 6x6 tactile switch (MODE, pokes through the case lid)
Bottom side : ESP32-C3 SuperMini (USB-C at the left board edge), 1000 uF bulk capacitor,
              a 4-pin header for an optional DS3231 clock module
Copper      : top = +5 V fill, bottom = GND fill, plus a handful of signal tracks
Coordinates : X along the meter (tube t at X = (t - 3.5) * pitch), Y = back, top view.
"""
from __future__ import annotations

import json
import math

import pcbnew as P

import kicad_util as ku
from kicad_util import ROOT, pp, setnet, track, via

SPLIT_AFTER = (3, 5)  # the printed case is split after these tubes (1-based): 3 + 2 + 3


def build(v: dict) -> tuple[P.BOARD, dict]:
    d = v["derived"]
    pitch, sy, cap_r = d["tube_pitch"], d["header_y"], d["base_od"] / 2
    HX = 3.5 * pitch + cap_r + 3.0  # board half-length
    HY = cap_r  # board half-width
    board = ku.new_board()
    net = ku.Nets(board)
    F, B = P.F_Cu, P.B_Cu
    V5, GND = net("+5V"), net("GND")

    # --- outline: rounded rectangle -----------------------------------------------------------
    r = 3.0
    for a, b in (((-HX + r, -HY), (HX - r, -HY)), ((HX, -HY + r), (HX, HY - r)),
                 ((HX - r, HY), (-HX + r, HY)), ((-HX, HY - r), (-HX, -HY + r))):
        ku.edge_line(board, a, b)
    for (cx, cy), a0 in (((HX - r, -HY + r), -90), ((HX - r, HY - r), 0), ((-HX + r, HY - r), 90), ((-HX + r, -HY + r), 180)):
        pt = lambda ang: (cx + r * math.cos(math.radians(ang)), cy + r * math.sin(math.radians(ang)))  # noqa: E731
        ku.edge_arc(board, pt(a0), pt(a0 + 45), pt(a0 + 90))

    # --- mounting holes: the two ends, and both sides of each case seam ----------------------
    seams = [(k - 4) * pitch for k in SPLIT_AFTER]
    hole_x = [-HX + 4.0, HX - 4.0] + [s + dx for s in seams for dx in (-5.0, 5.0)]
    holes = sorted((x, y) for x in hole_x for y in (-HY + 5.0, HY - 5.0))
    for i, (x, y) in enumerate(holes):
        ku.place(board, ku.fp_mount(board, f"H{i + 1}"), x, y)

    # --- sockets -------------------------------------------------------------------------------------
    socks = [ku.place(board, ku.fp_socket(board, f"J{t + 1}"), (t - 3.5) * pitch, sy) for t in range(8)]
    for s in socks:
        setnet(s, 2, V5)
        setnet(s, 3, GND)
    setnet(socks[7], 4, net("D_END"))

    # --- ESP32-C3 SuperMini under the left end, USB-C at the board edge ---------------------------
    xm = -HX + 11.26
    esp = None
    for rot in (90, 270, 0, 180):
        cand = ku.place(board, ku.fp_supermini(board, "U1"), xm, 0.0, rot=rot, bottom=True)
        if pp(cand, "5V")[0] < pp(cand, "IO0")[0] - 10:  # the 5V pin is next to the USB-C end
            esp = cand
            break
        board.Remove(cand)
    assert esp is not None
    assert pp(esp, "IO4")[1] < 0 < pp(esp, "IO9")[1], "expected the 5V/IO4 row in front and the IO5..IO21 row behind"
    setnet(esp, "5V", V5)
    setnet(esp, "GND", GND)
    for pin_, name in (("IO4", "D_GPIO4"), ("IO9", "BTN"), ("3V3", "+3V3"), ("IO5", "SDA"), ("IO6", "SCL")):
        setnet(esp, pin_, net(name))

    # --- level shifter, series resistor, decoupling (top, in front of the module) -----------------
    u2 = ku.place(board, ku.fp_sot23_5(board, "U2", "74AHCT1G125"), xm + 11.74, -12.0, rot=180)
    r1 = ku.place(board, ku.fp_0805(board, "R1", "330R", kind="R"), xm + 17.74, -14.8)
    c3 = ku.place(board, ku.fp_0805(board, "C3", "100nF"), xm + 12.74, -16.6)
    for num, n in ((5, V5), (1, GND), (3, GND), (2, net("D_GPIO4")), (4, net("D_SHIFT"))):
        setnet(u2, num, n)
    setnet(c3, 1, V5)
    setnet(c3, 2, GND)
    setnet(r1, 1, net("D_SHIFT"))
    setnet(r1, 2, net("D_T1"))
    setnet(socks[0], 1, net("D_T1"))
    for t in range(7):
        n = net(f"D_T{t + 2}")
        setnet(socks[t], 4, n)
        setnet(socks[t + 1], 1, n)

    # --- bulk capacitor and clock header (bottom), mode button (top, between tubes 1 and 2) ----
    c1 = ku.place(board, ku.fp_cp_radial(board, "C1", "1000uF 10V"), xm + 26.0, -13.0, bottom=True)
    if pp(c1, 1)[0] > pp(c1, 2)[0]:
        c1.SetOrientationDegrees(c1.GetOrientationDegrees() + 180)
    setnet(c1, 1, V5)
    setnet(c1, 2, GND)
    # J9's pads sit midway between the module's pins, so its 3V3 track can pass between them
    gap_x = (pp(esp, "IO20")[0] + pp(esp, "IO21")[0]) / 2
    j9 = ku.place(board, ku.fp_header(board, "J9", "1x4 pin header 2.54 (clock module)"), gap_x - 3.81, 19.5, bottom=True)
    j9_by_x = [n for _, n in sorted((pp(j9, n)[0], n) for n in (1, 2, 3, 4))]  # left -> right, top view
    j9_pin = dict(zip(("SDA", "SCL", "GND", "3V3"), j9_by_x))
    for name, n in (("SDA", net("SDA")), ("SCL", net("SCL")), ("GND", GND), ("3V3", net("+3V3"))):
        setnet(j9, j9_pin[name], n)
    sw = ku.place(board, ku.fp_tact6(board, "SW1"), -3.0 * pitch, HY - 4.5)
    sw_btn, sw_gnd = (1, 2) if pp(sw, 1)[1] > pp(sw, 2)[1] else (2, 1)  # the back pair is the signal
    setnet(sw, sw_btn, net("BTN"))
    setnet(sw, sw_gnd, GND)

    # --- tracks (the fills carry +5 V and GND; these are the signals) ---------------------------
    io4 = pp(esp, "IO4")
    a2 = pp(u2, 2)
    track(board, F, [io4, (io4[0], a2[1] + 1.3), (a2[0], a2[1] + 1.3), a2], net("D_GPIO4"))
    for num, dx, dy in ((1, 0.0, 1.8), (3, -1.5, 0.0)):  # /OE and GND of the shifter -> ground fill
        p_ = pp(u2, num)
        via(board, p_[0] + dx, p_[1] + dy, GND)
        track(board, F, [p_, (p_[0] + dx, p_[1] + dy)], GND)
    c3g = pp(c3, 2)
    via(board, c3g[0] + 1.4, c3g[1], GND)
    track(board, F, [c3g, (c3g[0] + 1.4, c3g[1])], GND)
    y4, r1a, r1b = pp(u2, 4), pp(r1, 1), pp(r1, 2)
    track(board, F, [y4, (y4[0], r1a[1]), r1a], net("D_SHIFT"))
    di1 = pp(socks[0], 1)
    xu = r1b[0] + 1.5
    track(board, F, [r1b, (xu, r1b[1]), (xu, di1[1] - 2.6), (di1[0], di1[1] - 2.6), di1], net("D_T1"))
    for t in range(7):  # DO -> next DI, straight along the socket row
        track(board, F, [pp(socks[t], 4), pp(socks[t + 1], 1)], socks[t].FindPadByNumber("4").GetNet())
    # 3V3 to the clock header: top layer, between the two pin rows, out between IO20 and IO21
    v33, j3 = pp(esp, "3V3"), pp(j9, j9_pin["3V3"])
    track(board, F, [v33, (v33[0], -2.0), (j3[0], -2.0), j3], net("+3V3"))
    # I2C and the button on the bottom layer
    sda, scl = pp(esp, "IO5"), pp(esp, "IO6")
    j1, j2 = pp(j9, j9_pin["SDA"]), pp(j9, j9_pin["SCL"])
    track(board, B, [sda, (sda[0], 13.6), (j1[0], 13.6), j1], net("SDA"))
    track(board, B, [scl, (scl[0], 11.9), (j2[0], 11.9), j2], net("SCL"))
    io9 = pp(esp, "IO9")
    sb, sb2 = sorted(ku.dpos(pd) for pd in sw.Pads() if pd.GetNumber() == str(sw_btn))
    track(board, B, [io9, (io9[0], 10.4), (sb[0] - 3.25, 10.4), (sb[0] - 3.25, sb[1]), sb, sb2], net("BTN"))

    # --- fills ---------------------------------------------------------------------------------------------
    rect = [(-HX - 1, -HY - 1), (HX + 1, -HY - 1), (HX + 1, HY + 1), (-HX - 1, HY + 1)]
    ku.zone(board, F, V5, rect, clearance=0.25, spoke=0.45, gap=0.3, min_w=0.25)
    ku.zone(board, B, GND, rect, clearance=0.25, spoke=0.45, gap=0.3, min_w=0.25)

    # --- silkscreen ----------------------------------------------------------------------------------------
    for t in range(8):
        x = (t - 3.5) * pitch
        ku.text(board, P.F_SilkS, x, sy + 2.6, "DI 5V G DO", 0.9)
        ku.text(board, P.F_SilkS, x, 0.0, f"TUBE {t + 1}", 1.8)
    ku.text(board, P.F_SilkS, 3.0 * pitch, -HY + 3.0, "DIVERGENCE METER BASE r2", 1.2)
    ku.text(board, P.F_SilkS, ku.dpos(sw)[0] - 9.0, ku.dpos(sw)[1], "MODE", 1.0)
    for name in ("SDA", "SCL", "GND", "3V3"):  # one label per pin, so it reads right from below
        ku.text(board, P.B_SilkS, pp(j9, j9_pin[name])[0], 22.6, {"GND": "G"}.get(name, name), 0.7, mirror=True)
    ku.text(board, P.B_SilkS, pp(j9, j9_pin["SDA"])[0] - 1.0, 16.2, "CLOCK", 0.8, mirror=True)
    ku.text(board, P.B_SilkS, xm + 26.0, 3.0, "ESP32-C3 SuperMini: parts side DOWN, USB-C at the edge",
            0.9, mirror=True)

    info = {
        "board": [2 * HX, 2 * HY],
        "holes": [list(h) for h in holes],
        "seams": seams,
        "sockets": [[(t - 3.5) * pitch, sy] for t in range(8)],
        "button": list(ku.dpos(sw)),
        "module": {"x": xm, "y": 0.0, "usb_edge_x": -HX},
        "bulk_cap": list(ku.dpos(c1)),
        "clock_header": {"pos": list(ku.dpos(j9)), "pins_left_to_right": ["SDA", "SCL", "GND", "3V3"]},
    }
    return board, info


def main() -> None:
    v = ku.variants.get()
    d = v["derived"]
    half = 3.5 * d["tube_pitch"] + d["base_od"] / 2 + 3.0
    ku.start(seed=20261130, origin=(round(half + 30.0), 100.0))
    board, info = build(v)
    ku.fill(board)
    path = ROOT / "pcb" / "base.kicad_pcb"
    ku.save(board, path)
    info.update(ku.board_info(board))
    (ROOT / "pcb" / "base_info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n")
    ku.save_footprints(board, ROOT / "pcb" / "divergence.pretty")
    nv, nu, msg = ku.drc(path)
    print(f"base  -> {path.relative_to(ROOT)}  {info['board'][0]:g} x {info['board'][1]:g} mm  DRC: {msg}")
    if nv or nu:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
