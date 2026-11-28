#!/usr/bin/env python3
"""Tube board: 11 LEDs, 2 capacitors and a 4-pin header under one tube.

    python3 pcb/gen_tube_board.py        (system python: needs KiCad's pcbnew)

Writes pcb/tube.kicad_pcb, pcb/tube_panel.kicad_pcb (as many boards as fit 100 x 100 mm,
joined by mouse bites), pcb/tube_info.json and firmware/divergence_meter/tube_map.h.
The script places AND routes the board, then runs `kicad-cli pcb drc` on it.

Layout (top view, Y = back): two LED columns at x = -4 and +4 with the LEDs interleaved
front to back.  Data enters at the back of the left column, runs to the front, crosses
over and comes back up the right column, so DIN and DOUT both sit by the header.
All parts are on the BOTTOM; the acrylic stands on the top.  Every LED's VDD pad faces the
centre line, where one +5 V spine on the top layer feeds them all; the rest of the top
layer is ground.
"""
from __future__ import annotations

import json
import math

import pcbnew as P

import kicad_util as ku
from kicad_util import ROOT, W_PWR, pp, setnet, track, via

PIN = {"DIN": 1, "5V": 2, "GND": 3, "DOUT": 4}  # header pin numbers, pin 1 = LEFT in the top view
SPINE_W = 0.6


def chain_order(d: dict) -> list[int]:
    """Panel indices in data order: left column back->front, then right column front->back."""
    left = sorted((p for p in d["panels"] if p["led_col"] == 0), key=lambda p: -p["y"])
    right = sorted((p for p in d["panels"] if p["led_col"] == 1), key=lambda p: p["y"])
    return [p["index"] for p in left + right]


def build_tube(v: dict) -> tuple[P.BOARD, dict]:
    d, led = v["derived"], v["led"]
    if led["mount"] != "reverse" or d["led_cols"] != 2 or d["header_side"] != "back":
        raise SystemExit("this router covers the two-column reverse-mount layout with the header at the back")
    board = ku.new_board()
    net = ku.Nets(board)
    R = d["pcb_d"] / 2
    ku.edge_circle(board, 0, 0, R)
    B, F = P.B_Cu, P.F_Cu
    V5, GND = net("+5V"), net("GND")

    order = chain_order(d)
    col = {p["index"]: p["led_col"] for p in d["panels"]}
    xy = {p["index"]: (p["tab_x"], p["y"]) for p in d["panels"]}
    sym = {p["index"]: p["symbol"] for p in d["panels"]}
    half_pad_y = led["pad_dy"] + led["pad_w"] / 2

    # --- LEDs: left column runs back->front (rotated 180), right column front->back -------
    leds = {}
    for i in order:
        fp = ku.fp_sk6812minie(board, led, f"D{i + 1}")
        leds[i] = ku.place(board, fp, *xy[i], rot=180 if col[i] == 0 else 0, bottom=True)
    for a, b in zip(order, order[1:]):
        if col[a] == col[b]:  # DOUT must face the next LED of its column
            assert (pp(leds[a], 2)[1] - xy[a][1]) * (xy[b][1] - xy[a][1]) > 0, f"D{a + 1} DOUT faces the wrong way"
    for i, fp in leds.items():  # VDD on the centre-line side, GND on the outside
        assert abs(pp(fp, 1)[0]) < abs(xy[i][0]) < abs(pp(fp, 3)[0]), f"D{i + 1} VDD is not on the inside"

    # --- header (bottom, pins down into the socket) ------------------------------------------
    hy = d["header_y"]
    hdr = ku.place(board, ku.fp_header(board, "J1"), 0, hy, bottom=True)
    if pp(hdr, 1)[0] > pp(hdr, 4)[0]:  # pin 1 goes on the left as seen from the top
        hdr.SetOrientationDegrees(hdr.GetOrientationDegrees() + 180)
    hx = {name: pp(hdr, n)[0] for name, n in PIN.items()}
    assert hx["DIN"] < hx["5V"] < hx["GND"] < hx["DOUT"], "header pin 1 must be on the left (top view)"

    # --- nets ------------------------------------------------------------------------------------
    for name, n in PIN.items():
        setnet(hdr, n, net({"5V": "+5V"}.get(name, name)))
    for fp in leds.values():
        setnet(fp, 1, V5)
        setnet(fp, 3, GND)
    setnet(leds[order[0]], 4, net("DIN"))
    for k in range(len(order) - 1):
        n = net(f"D{k + 1}")
        setnet(leds[order[k]], 2, n)
        setnet(leds[order[k + 1]], 4, n)
    setnet(leds[order[-1]], 2, net("DOUT"))

    # --- supply vias beside every LED's VDD and GND pad ---------------------------------------
    #     0.75 mm outboard of the pad centre and 0.91 mm past its end: clear of the data links
    v5_vias = []
    for i, fp in leds.items():
        lx, ly = xy[i]
        for num, n in ((1, V5), (3, GND)):
            px, py = pp(fp, num)
            vx = px + (0.75 if px > lx else -0.75)
            vy = py + (0.91 if py > ly else -0.91)
            via(board, vx, vy, n)
            track(board, B, [(vx, vy), (vx, py)], n)
            if n is V5:
                v5_vias.append((vx, vy))
    assert all(abs(vx) <= SPINE_W / 2 + ku.VIA_D / 2 - 0.15 for vx, _ in v5_vias), "+5V vias miss the spine"

    # --- data chain on the bottom layer ----------------------------------------------------------
    y_front = min(y for _, y in xy.values())
    yl = y_front - half_pad_y - 1.4  # the cross-over runs in front of both columns
    for a, b in zip(order, order[1:]):
        p1, p2 = pp(leds[a], 2), pp(leds[b], 4)
        n = leds[a].FindPadByNumber("2").GetNet()
        if col[a] == col[b]:  # through the FR4 web between the two cutouts
            ym = (xy[a][1] + xy[b][1]) / 2
            track(board, B, [p1, (p1[0], ym), (p2[0], ym), p2], n)
        else:
            track(board, B, [p1, (p1[0], yl), (p2[0] - 1.05, yl), (p2[0], yl + 1.05), p2], n)
    # header DIN -> first LED: down from the pin, 45 degrees out to the pad column
    din = pp(leds[order[0]], 4)
    y1 = din[1] + 0.8
    y2 = y1 + abs(hx["DIN"] - din[0])
    assert y2 <= hy - 1.2, "no room for the DIN diagonal"
    track(board, B, [(hx["DIN"], hy), (hx["DIN"], y2), (din[0], y1), din], net("DIN"))
    # last LED -> header DOUT
    dout = pp(leds[order[-1]], 2)
    track(board, B, [dout, (dout[0], dout[1] + 0.6), (hx["DOUT"], hy)], net("DOUT"))

    # --- capacitors (bottom) -----------------------------------------------------------------------
    # C2 100 nF at the front end of the spine, C1 10 uF beside the header
    yc2 = yl - 2.0
    c2 = ku.place(board, ku.fp_0805(board, "C2", "100nF"), 2.3375, yc2, bottom=True)
    c1 = ku.place(board, ku.fp_0805(board, "C1", "10uF"), 7.6, hy - 0.1, bottom=True)
    for c in (c1, c2):
        if pp(c, 1)[0] > pp(c, 2)[0]:  # pin 1 (+5V) on the left, toward the spine
            c.SetOrientationDegrees(c.GetOrientationDegrees() + 180)
        setnet(c, 1, V5)
        setnet(c, 2, GND)
    c2p, c2g = pp(c2, 1), pp(c2, 2)
    via(board, 0.0, yc2, V5)
    track(board, B, [c2p, (0.0, yc2)], V5, W_PWR)
    via(board, c2g[0] + 1.3, yc2, GND)
    track(board, B, [c2g, (c2g[0] + 1.3, yc2)], GND, W_PWR)
    # C1's vias sit on the bus line, between the back LED's cutout and the header pads
    y_bus = hy - 1.35
    c1p, c1g = pp(c1, 1), pp(c1, 2)
    for cp, n in ((c1p, V5), (c1g, GND)):
        via(board, cp[0], y_bus, n)
        track(board, B, [cp, (cp[0], y_bus)], n, W_PWR)

    # --- +5 V on the top layer: one spine down the centre line, between the cutout columns ----
    track(board, F, [(0.0, yc2), (0.0, y_bus), (hx["5V"], hy)], V5, SPINE_W)
    track(board, F, [(c1p[0], y_bus), (0.0, y_bus)], V5, W_PWR)

    # --- silkscreen -----------------------------------------------------------------------------------
    for name, n in PIN.items():
        lab = {"DIN": "DI", "DOUT": "DO", "GND": "G"}.get(name, name)
        ku.text(board, P.B_SilkS, pp(hdr, n)[0], hy + 2.0, lab, 0.8, mirror=True)
        ku.text(board, P.F_SilkS, pp(hdr, n)[0], hy + 2.0, lab, 0.8)
    for i in order:  # which numeral each LED lights, beside it on both sides of the board
        x = xy[i][0] + math.copysign(led["pad_outer"] + 2.6, xy[i][0])
        s = "." if sym[i] == "." else sym[i]
        ku.text(board, P.B_SilkS, x, xy[i][1], s, 1.3, mirror=True)
        ku.text(board, P.F_SilkS, x, xy[i][1], s, 1.3)
    ku.text(board, P.B_SilkS, 0, -R + 2.6, "DIVERGENCE TUBE r2", 0.9, mirror=True)
    ku.text(board, P.F_SilkS, 0, -R + 2.6, "FRONT", 1.2)

    ku.zone(board, F, GND, [((R + 0.5) * math.cos(2 * math.pi * k / 72), (R + 0.5) * math.sin(2 * math.pi * k / 72))
                            for k in range(72)])
    info = {
        "chain": order,
        "chain_symbols": [sym[i] for i in order],
        "header_pins": PIN,
        "pcb_d": d["pcb_d"],
        "cutout": led["cutout"],
        "leds": {f"D{i + 1}": {"panel": i, "symbol": sym[i], "chain_pos": k} for k, i in enumerate(order)},
    }
    return board, info


# ----------------------------------------------------------------------------- panel

def build_panel(tube: P.BOARD, d: dict, gap: float = 2.0, limit: float = 100.0) -> tuple[P.BOARD, int]:
    """n x n identical boards joined by mouse-bite tabs, as many as fit `limit` mm.
    Each copy gets its own nets (so DRC checks every board) and its own references
    (D101.., D201..: assembly houses want unique designators)."""
    R = d["pcb_d"] / 2
    n = max(1, int((limit + gap) // (2 * R + gap)))
    pitch = 2 * R + gap
    pan = ku.new_board()
    names = sorted(str(k) for k in tube.GetNetsByName().keys() if str(k))
    centers = [((c - (n - 1) / 2) * pitch, ((n - 1) / 2 - r) * pitch) for r in range(n) for c in range(n)]

    for k, (ox, oy) in enumerate(centers):
        off = ku.V(ox, -oy)
        netmap = {}
        for name in names:
            ni = P.NETINFO_ITEM(pan, f"B{k + 1}/{name.lstrip('/')}")
            pan.Add(ni)
            netmap[name] = ni
        for fp in sorted(tube.GetFootprints(), key=lambda f: f.GetReference()):
            c = ku.dup(fp)
            pan.Add(c)
            c.Move(off)
            ref = fp.GetReference()
            c.SetReference(f"{ref[0]}{k + 1}{int(ref[1:]):02d}")
            for pd in c.Pads():
                if pd.GetNetname() in netmap:
                    pd.SetNet(netmap[pd.GetNetname()])
        for t in tube.GetTracks():
            c = ku.dup(t)
            pan.Add(c)
            c.Move(off)
            if t.GetNetname() in netmap:
                c.SetNet(netmap[t.GetNetname()])
        for dr in tube.GetDrawings():
            if dr.GetLayer() != P.Edge_Cuts:  # the outline is redrawn below, with tabs
                c = ku.dup(dr)
                pan.Add(c)
                c.Move(off)

    tab_w = 2.6
    alpha = math.degrees(math.asin(tab_w / 2 / R))
    reach = math.sqrt(R**2 - (tab_w / 2) ** 2)
    mb = 0

    def at(cx, cy, ang):
        return (cx + R * math.cos(math.radians(ang)), cy + R * math.sin(math.radians(ang)))

    for ox, oy in centers:
        def has(dx, dy):
            return any(abs(c[0] - (ox + dx * pitch)) < 1e-6 and abs(c[1] - (oy + dy * pitch)) < 1e-6 for c in centers)

        dirs = [ang for ang, (dx, dy) in ((0, (1, 0)), (90, (0, 1)), (180, (-1, 0)), (270, (0, -1))) if has(dx, dy)]
        if not dirs:
            ku.edge_circle(pan, ox, oy, R)
            continue
        for k, a in enumerate(dirs):  # arcs between the tabs
            a0 = a + alpha
            a1 = dirs[(k + 1) % len(dirs)] - alpha + (360 if k == len(dirs) - 1 else 0)
            ku.edge_arc(pan, at(ox, oy, a0), at(ox, oy, (a0 + a1) / 2), at(ox, oy, a1))
        for ang in (a for a in dirs if a in (0, 90)):  # tab sides + mouse bites, toward +X and +Y
            for sgn in (-1, 1):
                if ang == 0:
                    ku.edge_line(pan, (ox + reach, oy + sgn * tab_w / 2), (ox + pitch - reach, oy + sgn * tab_w / 2))
                else:
                    ku.edge_line(pan, (ox + sgn * tab_w / 2, oy + reach), (ox + sgn * tab_w / 2, oy + pitch - reach))
            for end in (0, 1):
                mb += 1
                off = R - 0.1 if end == 0 else pitch - R + 0.1
                if ang == 0:
                    ku.place(pan, ku.fp_mousebite(pan, f"MB{mb}"), ox + off, oy, rot=90)
                else:
                    ku.place(pan, ku.fp_mousebite(pan, f"MB{mb}"), ox, oy + off)

    for k, (ox, oy) in enumerate(centers):
        ku.zone(pan, P.F_Cu, pan.FindNet(f"B{k + 1}/GND"),
                [(ox + (R + 0.5) * math.cos(2 * math.pi * j / 72), oy + (R + 0.5) * math.sin(2 * math.pi * j / 72))
                 for j in range(72)])
    return pan, n * n


def write_firmware_map(info: dict) -> None:
    """firmware/divergence_meter/tube_map.h: which LED (0..10 along the chain) lights each symbol."""
    idx = [info["chain_symbols"].index(c) for c in "0123456789."]
    dst = ROOT / "firmware" / "divergence_meter" / "tube_map.h"
    dst.write_text(
        "// GENERATED by pcb/gen_tube_board.py from the tube board's data chain. Do not edit.\n"
        f"// LED 0 is the first on the chain: {' '.join(info['chain_symbols'])}\n"
        "#pragma once\n#include <stdint.h>\n\n"
        "constexpr uint8_t LEDS_PER_TUBE = 11;\n"
        "// SYMBOL_LED[k]: LED index inside a tube for symbol \"0123456789.\"[k]\n"
        f"constexpr uint8_t SYMBOL_LED[11] = {{{', '.join(map(str, idx))}}};\n"
    )


def main() -> None:
    ku.start(seed=20261129)
    v = ku.variants.get()
    out = ROOT / "pcb"
    board, info = build_tube(v)
    ku.fill(board)
    tube_path = out / "tube.kicad_pcb"
    ku.save(board, tube_path)
    info.update(ku.board_info(board))
    (out / "tube_info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False) + "\n")
    write_firmware_map(info)
    nv, nu, msg = ku.drc(tube_path)
    print(f"tube  -> {tube_path.relative_to(ROOT)}  DRC: {msg}")

    tube = P.LoadBoard(str(tube_path))  # the panel copies exactly what is on disk
    pan, count = build_panel(tube, v["derived"])
    ku.fill(pan)
    pan_path = out / "tube_panel.kicad_pcb"
    ku.save(pan, pan_path)
    pv, pu, pmsg = ku.drc(pan_path)
    print(f"panel -> {pan_path.relative_to(ROOT)}  {count} boards  DRC: {pmsg}")
    ku.save_footprints(tube, out / "divergence.pretty")
    print("data chain:", " ".join(info["chain_symbols"]))
    if nv or nu or pv or pu:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
