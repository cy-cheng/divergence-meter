#!/usr/bin/env python3
"""Generate the per-tube LED board (KiCad 10) and its 3x3 panel.

Uses KiCad's own Python module, so run it with the SYSTEM python (not uv):

    python3 pcb/gen_tube_board.py --variant nixie

The board is placed AND routed by this script (deterministic routes through the FR4 webs
between the LED cutouts), then checked with `kicad-cli pcb drc`.

Outputs pcb/<variant>/tube.kicad_pcb, pcb/<variant>/panel3x3.kicad_pcb (+ the footprint
library pcb/divergence.pretty).  All geometry comes from build/variants.json.

Board coordinates: X right, Y = back of the tube (KiCad draws it UP), viewed from the TOP
(the side the acrylic stands on).  All LEDs, caps and the header sit on the BOTTOM side.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import pcbnew as P

ROOT = Path(__file__).resolve().parent.parent
MM = P.FromMM
CX, CY = 100.0, 100.0  # board centre on the KiCad sheet


def K(x: float, y: float) -> P.VECTOR2I:
    """Design coords (Y up = back) -> KiCad (y down)."""
    return P.VECTOR2I(MM(CX + x), MM(CY - y))


def V(x: float, y: float) -> P.VECTOR2I:
    return P.VECTOR2I(MM(x), MM(y))


# ----------------------------------------------------------------------------- footprints

def _pad(fp, num, x, y, w, h, kind="smd", shape=P.PAD_SHAPE_ROUNDRECT, drill=0.0):
    pad = P.PAD(fp)
    pad.SetNumber(str(num))
    if kind == "smd":
        pad.SetAttribute(P.PAD_ATTRIB_SMD)
        pad.SetLayerSet(P.PAD.SMDMask())
    elif kind == "pth":
        pad.SetAttribute(P.PAD_ATTRIB_PTH)
        pad.SetLayerSet(P.PAD.PTHMask())
        pad.SetDrillSize(V(drill, drill))
    else:  # npth
        pad.SetAttribute(P.PAD_ATTRIB_NPTH)
        pad.SetLayerSet(P.PAD.UnplatedHoleMask())
        pad.SetDrillSize(V(drill, drill))
    pad.SetShape(shape)
    pad.SetSize(V(w, h))
    if shape == P.PAD_SHAPE_ROUNDRECT:
        pad.SetRoundRectRadiusRatio(0.2)
    pad.SetFPRelativePosition(V(x, y))
    fp.Add(pad)
    return pad


def _line(parent, layer, x0, y0, x1, y1, w=0.12):
    s = P.PCB_SHAPE(parent)
    s.SetShape(P.SHAPE_T_SEGMENT)
    s.SetLayer(layer)
    s.SetStart(V(x0, y0))
    s.SetEnd(V(x1, y1))
    s.SetWidth(MM(w))
    parent.Add(s)
    return s


def _rect(parent, layer, x0, y0, x1, y1, w=0.05):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        _line(parent, layer, *a, *b, w=w)


def _fp(board, lib_name, ref, value):
    fp = P.FOOTPRINT(board)
    fp.SetFPID(P.LIB_ID("divergence", lib_name))
    fp.SetReference(ref)
    fp.SetValue(value)
    for f in (fp.Reference(), fp.Value()):
        f.SetLayer(P.F_Fab)
        f.SetTextSize(V(0.6, 0.6))
        f.SetTextThickness(MM(0.1))
    return fp


def fp_sk6812minie(board, led: dict, ref: str):
    """Front-side definition (as in the datasheet's 'recommended PCB' view); flipped to B.Cu."""
    fp = _fp(board, "LED_SK6812MINI-E_ReverseMount", ref, "SK6812MINI-E")
    c = led["pad_inner"] + led["pad_len"] / 2
    dy = led["pad_dy"]
    pw, ph = led["pad_len"], led["pad_w"]
    for num, (sx, sy) in {1: (-1, -1), 2: (-1, 1), 3: (1, 1), 4: (1, -1)}.items():  # VDD DOUT GND DIN
        _pad(fp, num, sx * c, sy * dy, pw, ph)
    cw, chh = led["cutout"]
    _rect(fp, P.Edge_Cuts, -cw / 2, -chh / 2, cw / 2, chh / 2, w=0.05)
    ox, oy = led["pad_outer"] + 0.1, chh / 2 + 0.1
    _rect(fp, P.F_CrtYd, -ox, -oy, ox, oy, w=0.05)
    _rect(fp, P.F_Fab, -1.6, -1.4, 1.6, 1.4, w=0.1)
    _line(fp, P.F_Fab, 1.6, 0.9, 1.1, 1.4, w=0.1)  # package chamfer ("C角") = pin 3 GND corner
    return fp


def fp_c0805(board, ref: str, value: str):
    fp = _fp(board, "C_0805_HandSolder", ref, value)
    for num, sx in ((1, -1), (2, 1)):
        _pad(fp, num, sx * 1.0375, 0, 1.175, 1.45)
    _rect(fp, P.F_CrtYd, -1.9, -0.95, 1.9, 0.95)
    _rect(fp, P.F_Fab, -1.0, -0.625, 1.0, 0.625, w=0.1)
    return fp


def fp_header(board, ref: str, n: int = 4):
    """1xN 2.54 mm pins, centred; pin 1 ends up LEFT in the top view after flipping."""
    fp = _fp(board, f"PinHeader_1x{n:02d}_P2.54_Centered", ref, "socket pins")
    x0 = (n - 1) * 2.54 / 2
    for k in range(n):
        _pad(fp, k + 1, x0 - k * 2.54, 0, 1.7, 1.7, kind="pth",
             shape=P.PAD_SHAPE_RECT if k == 0 else P.PAD_SHAPE_CIRCLE, drill=1.0)
    _rect(fp, P.F_CrtYd, -x0 - 1.3, -1.3, x0 + 1.3, 1.3)
    _rect(fp, P.F_SilkS, -x0 - 1.27, -1.27, x0 + 1.27, 1.27, w=0.12)
    return fp


def fp_mousebite(board, ref: str, n: int, pitch: float = 0.75, drill: float = 0.5):
    fp = _fp(board, "MouseBite", ref, "mousebite")
    for k in range(n):
        _pad(fp, "", (k - (n - 1) / 2) * pitch, 0, drill, drill, kind="npth", shape=P.PAD_SHAPE_CIRCLE, drill=drill)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    return fp


# ----------------------------------------------------------------------------- board

def dup(item):
    try:
        n = item.Duplicate(False)
    except TypeError:
        n = item.Duplicate()
    return n.Cast() if hasattr(n, "Cast") else n


RULES = {  # JLCPCB 2-layer capabilities with margin
    "min_clearance": 0.15, "min_copper_edge_clearance": 0.2, "min_track_width": 0.2,
    "min_via_diameter": 0.5, "min_via_annular_width": 0.1, "min_through_hole_diameter": 0.3,
    "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0,
}


def write_project(pcb_path: Path) -> None:
    """KiCad keeps design rules in the .kicad_pro, so write one next to each board."""
    pro = {
        "board": {"design_settings": {"rules": RULES}},
        "net_settings": {"classes": [{"name": "Default", "clearance": 0.15, "track_width": 0.25,
                                       "via_diameter": 0.6, "via_drill": 0.3, "wire_width": 6, "bus_width": 12,
                                       "schematic_color": "rgba(0, 0, 0, 0.000)", "pcb_color": "rgba(0, 0, 0, 0.000)",
                                       "line_style": 0, "priority": 2147483647,
                                       "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
                                       "microvia_diameter": 0.3, "microvia_drill": 0.1}],
                         "meta": {"version": 3}},
        "meta": {"filename": pcb_path.with_suffix(".kicad_pro").name, "version": 1},
    }
    pcb_path.with_suffix(".kicad_pro").write_text(json.dumps(pro, indent=2))


def setup_rules(board):
    ds = board.GetDesignSettings()
    ds.m_CopperEdgeClearance = MM(0.2)
    ds.m_HoleClearance = MM(0.2)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.15))
    nc.SetTrackWidth(MM(0.25))
    nc.SetViaDiameter(MM(0.6))
    nc.SetViaDrill(MM(0.3))
    board.SetCopperLayerCount(2)


def circle_edge(board, x, y, r):
    s = P.PCB_SHAPE(board)
    s.SetShape(P.SHAPE_T_CIRCLE)
    s.SetLayer(P.Edge_Cuts)
    s.SetCenter(K(x, y))
    s.SetEnd(K(x + r, y))
    s.SetWidth(MM(0.05))
    board.Add(s)
    return s


def text(board, layer, x, y, s, size=0.8, mirror=False):
    t = P.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetPosition(K(x, y))
    t.SetTextSize(V(size, size))
    t.SetTextThickness(MM(size * 0.15))
    if mirror:
        t.SetMirrored(True)
    board.Add(t)
    return t


def chain_order(v: dict) -> list[int]:
    """Daisy-chain order of panel indices: serpentine over LED columns, starting at the FRONT
    of column 0 so the chain ends at the back, next to the header's DOUT pin."""
    d = v["derived"]
    cols: dict[int, list[int]] = {}
    for p in d["panels"]:
        cols.setdefault(p["led_col"], []).append(p["index"])
    order: list[int] = []
    for c in sorted(cols):
        idx = sorted(cols[c], key=lambda i: d["panels"][i]["y"])  # front -> back
        order += idx if c % 2 == 0 else idx[::-1]
    return order


# header pin numbers (pin 1 = LEFT in the top view)
PIN = {"DIN": 1, "5V": 2, "GND": 3, "DOUT": 4}
W_SIG, W_PWR = 0.25, 0.4
VIA_D, VIA_DRILL = 0.6, 0.3


def track(board, layer, pts, net, width=W_SIG):
    for a, b in zip(pts, pts[1:]):
        t = P.PCB_TRACK(board)
        t.SetStart(K(*a))
        t.SetEnd(K(*b))
        t.SetWidth(MM(width))
        t.SetLayer(layer)
        t.SetNet(net)
        board.Add(t)


def via(board, x, y, net):
    vi = P.PCB_VIA(board)
    vi.SetPosition(K(x, y))
    vi.SetDrill(MM(VIA_DRILL))
    vi.SetWidth(MM(VIA_D))
    vi.SetNet(net)
    board.Add(vi)
    return vi


def dpos(item) -> tuple[float, float]:
    """KiCad position -> design coords."""
    p = item.GetPosition()
    return (round(P.ToMM(p.x) - CX, 4), round(CY - P.ToMM(p.y), 4))


def build_tube(v: dict) -> tuple[P.BOARD, dict]:
    d = v["derived"]
    led = v["led"]
    if led["mount"] != "reverse" or d["led_cols"] != 3 or d["header_side"] != "back":
        raise SystemExit(f"variant {v['id']}: the hand-routed board currently covers the 3-column "
                         "reverse-mount layout (nixie). Others: place+route in KiCad.")
    board = P.BOARD()
    setup_rules(board)
    R = d["pcb_d"] / 2
    circle_edge(board, 0, 0, R)

    nets: dict[str, P.NETINFO_ITEM] = {}

    def net(name):
        if name not in nets:
            ni = P.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    order = chain_order(v)
    col_of = {p["index"]: p["led_col"] for p in d["panels"]}
    xy = {p["index"]: (p["tab_x"], p["y"]) for p in d["panels"]}

    # --- LEDs: bottom side; rotate so DOUT faces the next LED in the column --------
    leds = {}
    for p in d["panels"]:
        i = p["index"]
        fp = fp_sk6812minie(board, led, f"D{i + 1}")
        fp.SetPosition(K(*xy[i]))
        board.Add(fp)
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        # after the flip, orientation 0 puts DOUT at the back: right for even columns,
        # which run front->back (+Y); odd columns run back->front and get 180
        fp.SetOrientationDegrees(0 if col_of[i] % 2 == 0 else 180)
        leds[i] = fp

    def pad(fp, num):
        return fp.FindPadByNumber(str(num))

    def pp(fp, num):
        return dpos(pad(fp, num))

    # sanity: DOUT must sit on the side facing the next LED of the same column
    for a, b in zip(order, order[1:]):
        if col_of[a] == col_of[b]:
            ya, yb = xy[a][1], xy[b][1]
            assert (pp(leds[a], 2)[1] - ya) * (yb - ya) > 0, f"D{a + 1} DOUT faces the wrong way"

    # --- header (bottom, pins down into the socket) ---------------------------------
    hdr = fp_header(board, "J1")
    hdr.SetPosition(K(0, d["header_y"]))
    board.Add(hdr)
    hdr.Flip(hdr.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    hx = {name: pp(hdr, n)[0] for name, n in PIN.items()}
    assert hx["DIN"] < hx["DOUT"], "header pin 1 should be on the left (top view)"
    hy = d["header_y"]

    # --- capacitors -------------------------------------------------------------------
    cpos = {"C1": ("10uF", (7.6, hy - 0.1)), "C2": ("100nF", (5.5, -R + 3.9))}
    caps = {}
    for ref, (val, (x, y)) in cpos.items():
        fp = fp_c0805(board, ref, val)
        fp.SetPosition(K(x, y))
        board.Add(fp)
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        if pp(fp, 1)[0] > pp(fp, 2)[0]:  # keep pin 1 (+5V) on the left
            fp.SetOrientationDegrees(fp.GetOrientationDegrees() + 180)
        assert pp(fp, 1)[0] < pp(fp, 2)[0]
        caps[ref] = fp

    # --- nets ----------------------------------------------------------------------------
    V5, GND = net("+5V"), net("GND")
    for name, n in PIN.items():
        pad(hdr, n).SetNet(net({"5V": "+5V"}.get(name, name)))
    for fp in leds.values():
        pad(fp, 1).SetNet(V5)
        pad(fp, 3).SetNet(GND)
    for fp in caps.values():
        pad(fp, 1).SetNet(V5)
        pad(fp, 2).SetNet(GND)
    pad(leds[order[0]], 4).SetNet(net("DIN"))
    for k in range(len(order) - 1):
        n = net(f"D{k + 1}")
        pad(leds[order[k]], 2).SetNet(n)
        pad(leds[order[k + 1]], 4).SetNet(n)
    pad(leds[order[-1]], 2).SetNet(net("DOUT"))

    B, F = P.B_Cu, P.F_Cu
    pad_outer = led["pad_outer"]

    # --- supply vias next to every LED's VDD and GND pad -----------------------------------
    #     0.75 mm outboard of the pad centre, 0.91 mm past its end: clears the data channels
    vdd_vias = []
    for i, fp in leds.items():
        lx, ly = xy[i]
        for num, n in ((1, V5), (3, GND)):
            px, py = pp(fp, num)
            vx = px + (0.75 if px > lx else -0.75)
            vy = py + (0.91 if py > ly else -0.91)
            via(board, vx, vy, n)
            track(board, B, [(vx, vy), (vx, py)], n, W_SIG)
            if n is V5:
                vdd_vias.append((vx, vy, col_of[i]))

    # --- data chain on the bottom layer ----------------------------------------------------
    def chain_net(k):  # net between order[k] and order[k+1]
        return pad(leds[order[k]], 2).GetNet()

    for k, (a, b) in enumerate(zip(order, order[1:])):
        p1, p2 = pp(leds[a], 2), pp(leds[b], 4)
        n = chain_net(k)
        if col_of[a] == col_of[b]:  # through the FR4 web between the two cutouts
            ym = (xy[a][1] + xy[b][1]) / 2
            track(board, B, [p1, (p1[0], ym), (p2[0], ym), p2], n)
        elif p1[1] > 0:  # column change at the BACK: run behind the LEDs
            yl = max(xy[a][1], xy[b][1]) + led["pad_dy"] + led["pad_w"] / 2 + 0.8
            track(board, B, [p1, (p1[0], yl), (p2[0], yl), p2], n)
        else:  # column change at the FRONT
            yl = min(xy[a][1], xy[b][1]) - led["pad_dy"] - led["pad_w"] / 2 - 1.1
            xe = p2[0] - 1.05
            track(board, B, [p1, (p1[0], yl), (xe, yl), (p2[0], yl + 1.05), p2], n)

    # DIN: header pin 1 -> around the left edge -> front LED of column 0
    first = order[0]
    din_pad = pp(leds[first], 4)
    x_out = min(x for x, _ in xy.values()) - pad_outer - 0.55
    y_back = hy - 1.3
    y_front = min(xy[i][1] for i in xy if col_of[i] == col_of[first]) - 2.8
    track(board, B, [(hx["DIN"], hy), (hx["DIN"], y_back), (x_out + 1.1, y_back), (x_out, y_back - 1.1),
                     (x_out, y_front + 0.8), (x_out + 0.8, y_front), (din_pad[0] - 0.85, y_front),
                     (din_pad[0], y_front + 0.85), din_pad], net("DIN"))
    # DOUT: last LED -> header pin 4
    last = pp(leds[order[-1]], 2)
    track(board, B, [last, (last[0], hy - 1.0), (hx["DOUT"], hy)], net("DOUT"))

    # --- +5V distribution on the top layer (the rest of the top is a GND pour) ---------------
    y_bus = hy - 1.9
    by_col: dict[int, list[tuple[float, float]]] = {}
    for vx, vy, c in vdd_vias:
        by_col.setdefault(c, []).append((vx, vy))
    # columns 1 and 2 have their +5V vias 0.8 mm apart: one spine between them
    spine_x = (by_col[1][0][0] + by_col[2][0][0]) / 2
    ys = [vy for c in (1, 2) for _, vy in by_col[c]]
    c2y = pp(caps["C2"], 1)[1]
    track(board, F, [(spine_x, c2y + 1.0), (spine_x, y_bus)], V5, W_PWR)
    # column 0: its own line up the left, then a 45-degree hop onto the bus
    x0 = by_col[0][0][0]
    y0s = [vy for _, vy in by_col[0]]
    track(board, F, [(x0, min(y0s)), (x0, y_bus - 3.0), (x0 + 3.0, y_bus), (spine_x, y_bus)], V5, W_PWR)
    track(board, F, [(hx["5V"], y_bus), (hx["5V"], hy)], V5, W_PWR)

    # capacitors
    c1p, c1g = pp(caps["C1"], 1), pp(caps["C1"], 2)
    via(board, c1p[0], c1p[1] + 1.3, V5)
    track(board, B, [c1p, (c1p[0], c1p[1] + 1.3)], V5, W_PWR)
    track(board, F, [(c1p[0], c1p[1] + 1.3), (spine_x + 1.4, y_bus), (spine_x, y_bus)], V5, W_PWR)
    via(board, c1g[0], c1g[1] + 1.3, GND)
    track(board, B, [c1g, (c1g[0], c1g[1] + 1.3)], GND, W_PWR)
    c2p, c2g = pp(caps["C2"], 1), pp(caps["C2"], 2)
    via(board, c2p[0] - 1.3, c2p[1], V5)
    track(board, B, [c2p, (c2p[0] - 1.3, c2p[1])], V5, W_PWR)
    track(board, F, [(c2p[0] - 1.3, c2p[1]), (spine_x, c2p[1] + 0.8), (spine_x, c2y + 1.0)], V5, W_PWR)
    via(board, c2g[0] + 1.1, c2g[1], GND)
    track(board, B, [c2g, (c2g[0] + 1.1, c2g[1])], GND, W_PWR)

    # --- silkscreen -----------------------------------------------------------------------------
    syms = " ".join(p["symbol"] for p in d["panels"])
    text(board, P.B_SilkS, -3.4, -R + 2.6, f"DIVERGENCE {v['id'].upper()} v0.1", 0.6, mirror=True)
    for lab, n in PIN.items():
        text(board, P.B_SilkS, pp(hdr, n)[0], hy + 1.8, {"DIN": "DI", "DOUT": "DO", "GND": "G"}.get(lab, lab),
             0.6, mirror=True)
    text(board, P.F_SilkS, 0, -R + 1.4, "FRONT", 0.8)

    parts = []
    for fp in board.GetFootprints():
        pads = [{"num": pd.GetNumber(), "net": pd.GetNetname(), "pos": dpos(pd),
                 "size": [round(P.ToMM(pd.GetSize().x), 3), round(P.ToMM(pd.GetSize().y), 3)],
                 "drill": round(P.ToMM(pd.GetDrillSize().x), 3)} for pd in fp.Pads()]
        parts.append({"ref": fp.GetReference(), "value": fp.GetValue(), "pos": dpos(fp),
                      "rot": fp.GetOrientationDegrees(), "bottom": fp.IsFlipped(), "pads": pads})
    leds = {f"D{i + 1}": {"panel": i, "symbol": d["panels"][i]["symbol"], "chain_pos": order.index(i)}
            for i in range(len(order))}
    info = {"chain": order, "chain_symbols": [d["panels"][i]["symbol"] for i in order],
            "header_pins": PIN, "front_to_back": syms, "pcb_d": d["pcb_d"],
            "cutout": led["cutout"], "parts": parts, "leds": leds}
    return board, info


def add_gnd_pour(board, R: float, offset=(0.0, 0.0), net_name="GND"):
    gnd = board.FindNet(net_name)
    for layer in (P.F_Cu,):
        z = P.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetPadConnection(P.ZONE_CONNECTION_THERMAL)
        z.SetLocalClearance(MM(0.2))
        z.SetMinThickness(MM(0.2))
        z.SetThermalReliefGap(MM(0.25))
        z.SetThermalReliefSpokeWidth(MM(0.3))
        ol = z.Outline()
        ol.NewOutline()
        for k in range(72):
            a = 2 * math.pi * k / 72
            ol.Append(K(offset[0] + (R + 0.5) * math.cos(a), offset[1] + (R + 0.5) * math.sin(a)))
        board.Add(z)


def fill(board):
    board.BuildConnectivity()  # moved copies keep stale connectivity otherwise -> fills dropped as islands
    P.ZONE_FILLER(board).Fill(board.Zones())


# ----------------------------------------------------------------------------- panel

def build_panel(tube: P.BOARD, v: dict, cols: int = 3, rows: int = 3, gap: float = 2.0) -> P.BOARD:
    """3x3 panel of identical tube boards joined by mouse-bite tabs (no frame)."""
    d = v["derived"]
    R = d["pcb_d"] / 2
    pitch = 2 * R + gap
    pan = P.BOARD()
    setup_rules(pan)
    names = [str(n) for n in tube.GetNetsByName().keys() if str(n)]

    centers = []
    for r_ in range(rows):
        for c_ in range(cols):
            centers.append(((c_ - (cols - 1) / 2) * pitch, ((rows - 1) / 2 - r_) * pitch))

    for k, (ox, oy) in enumerate(centers):
        off = V(ox, -oy)
        netmap = {}
        for name in names:  # each copy gets its own nets, so DRC checks every board fully
            nn = P.NETINFO_ITEM(pan, f"B{k + 1}{name}" if name.startswith("/") else f"B{k + 1}/{name}")
            pan.Add(nn)
            netmap[name] = nn
        for fp in tube.GetFootprints():
            n = dup(fp)
            pan.Add(n)
            n.Move(off)
            for pd in n.Pads():
                nm = pd.GetNetname()
                if nm in netmap:
                    pd.SetNet(netmap[nm])
        for t in tube.GetTracks():
            n = dup(t)
            pan.Add(n)
            n.Move(off)
            nm = t.GetNetname()
            if nm in netmap:
                n.SetNet(netmap[nm])
        for dr in tube.GetDrawings():
            if dr.GetLayer() == P.Edge_Cuts:
                continue  # board outline redrawn below with tabs
            n = dup(dr)
            pan.Add(n)
            n.Move(off)

    # outlines with tabs -------------------------------------------------------
    tab_w = 2.6
    alpha = math.degrees(math.asin(tab_w / 2 / R))
    xs = sorted({c[0] for c in centers})
    ys = sorted({c[1] for c in centers})
    mb = 0
    for (ox, oy) in centers:
        dirs = []
        if ox + pitch / 2 < xs[-1] + 1e-6 or any(abs(c[0] - (ox + pitch)) < 1e-6 and abs(c[1] - oy) < 1e-6 for c in centers):
            pass
        for ang, (dx, dy) in ((0, (1, 0)), (90, (0, 1)), (180, (-1, 0)), (270, (0, -1))):
            if any(abs(c[0] - (ox + dx * pitch)) < 1e-6 and abs(c[1] - (oy + dy * pitch)) < 1e-6 for c in centers):
                dirs.append(ang)
        # arcs between tabs
        cuts = sorted(dirs)
        if not cuts:
            circle_edge(pan, ox, oy, R)
            continue
        for k, a in enumerate(cuts):
            a0 = a + alpha
            a1 = (cuts[(k + 1) % len(cuts)] - alpha) + (360 if k == len(cuts) - 1 else 0)
            am = (a0 + a1) / 2
            s = P.PCB_SHAPE(pan)
            s.SetShape(P.SHAPE_T_ARC)
            s.SetLayer(P.Edge_Cuts)
            s.SetWidth(MM(0.05))
            pt = lambda ang: K(ox + R * math.cos(math.radians(ang)), oy + R * math.sin(math.radians(ang)))
            s.SetArcGeometry(pt(a0), pt(am), pt(a1))
            pan.Add(s)
        # tab side lines + mouse bites (draw only towards +X and +Y neighbours)
        hx = math.sqrt(R**2 - (tab_w / 2) ** 2)
        for ang in dirs:
            if ang not in (0, 90):
                continue
            for sgn in (-1, 1):
                if ang == 0:
                    a, b = (ox + hx, oy + sgn * tab_w / 2), (ox + pitch - hx, oy + sgn * tab_w / 2)
                else:
                    a, b = (ox + sgn * tab_w / 2, oy + hx), (ox + sgn * tab_w / 2, oy + pitch - hx)
                s = P.PCB_SHAPE(pan)
                s.SetShape(P.SHAPE_T_SEGMENT)
                s.SetLayer(P.Edge_Cuts)
                s.SetWidth(MM(0.05))
                s.SetStart(K(*a))
                s.SetEnd(K(*b))
                pan.Add(s)
            for end in (0, 1):
                mb += 1
                fp = fp_mousebite(pan, f"MB{mb}", 3)
                if ang == 0:
                    x = ox + R - 0.1 if end == 0 else ox + pitch - R + 0.1
                    fp.SetPosition(K(x, oy))
                    fp.SetOrientationDegrees(90)
                else:
                    y = oy + R - 0.1 if end == 0 else oy + pitch - R + 0.1
                    fp.SetPosition(K(ox, y))
                pan.Add(fp)

    for k, (ox, oy) in enumerate(centers):
        add_gnd_pour(pan, R, (ox, oy), net_name=f"B{k + 1}/GND")
    text(pan, P.F_SilkS, 0, -(rows / 2) * pitch + 0.3, "", 0.8)
    return pan


# ----------------------------------------------------------------------------- outputs

def drc(path: Path) -> str:
    rpt = path.with_suffix(".drc.json")
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-error", "-o", str(rpt), str(path)],
                   capture_output=True, text=True)
    try:
        j = json.loads(rpt.read_text())
        v = j.get("violations", [])
        u = j.get("unconnected_items", [])
        kinds: dict[str, int] = {}
        for x in v:
            kinds[x["type"]] = kinds.get(x["type"], 0) + 1
        return f"{len(v)} violations {kinds}, {len(u)} unconnected"
    except Exception as e:  # noqa: BLE001
        return f"drc failed: {e}"


def write_firmware_map(v: dict, info: dict) -> None:
    """firmware/divergence_meter/tube_map.h: which LED (0..10 along the chain) lights each symbol."""
    syms = "0123456789."
    idx = [info["chain_symbols"].index(c) for c in syms]
    h = (
        "// GENERATED by pcb/gen_tube_board.py from the tube PCB chain order - do not edit.\n"
        f"// variant: {v['id']}   chain (LED 0 first): {' '.join(info['chain_symbols'])}\n"
        "#pragma once\n#include <stdint.h>\n\n"
        "constexpr uint8_t LEDS_PER_TUBE = 11;\n"
        "// SYMBOL_LED[k]: LED index inside a tube for symbol \"0123456789.\"[k]\n"
        f"constexpr uint8_t SYMBOL_LED[11] = {{{', '.join(map(str, idx))}}};\n"
    )
    dst = ROOT / "firmware" / "divergence_meter" / "tube_map.h"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(h)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="nixie")
    a = ap.parse_args()
    data = json.loads((ROOT / "build" / "variants.json").read_text())
    v = next(x for x in data["variants"] if x["id"] == a.variant)
    out = ROOT / "pcb" / v["id"]
    out.mkdir(parents=True, exist_ok=True)

    board, info = build_tube(v)
    tube_path = out / "tube.kicad_pcb"
    add_gnd_pour(board, v["derived"]["pcb_d"] / 2)
    fill(board)
    P.SaveBoard(str(tube_path), board)
    write_project(tube_path)
    print(f"tube  -> {tube_path.relative_to(ROOT)}  hand-routed  DRC: {drc(tube_path)}")
    (out / "tube_info.json").write_text(json.dumps(info, indent=1))
    write_firmware_map(v, info)

    # reload the saved board so the panel copies exactly what is on disk
    tube = P.LoadBoard(str(tube_path))
    pan = build_panel(tube, v)
    fill(pan)
    pan_path = out / "panel3x3.kicad_pcb"
    P.SaveBoard(str(pan_path), pan)
    write_project(pan_path)
    print(f"panel -> {pan_path.relative_to(ROOT)}  DRC: {drc(pan_path)}")

    # footprint library for hand edits
    lib = ROOT / "pcb" / "divergence.pretty"
    lib.mkdir(exist_ok=True)
    io = P.PCB_IO_MGR.FindPlugin(P.PCB_IO_MGR.KICAD_SEXP)
    seen = set()
    for fp in tube.GetFootprints():
        name = fp.GetFPID().GetLibItemName().wx_str() if hasattr(fp.GetFPID().GetLibItemName(), "wx_str") else str(fp.GetFPID().GetLibItemName())
        if name in seen:
            continue
        seen.add(name)
        c = dup(fp)
        if c.IsFlipped():
            c.Flip(c.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        c.SetPosition(V(0, 0))
        c.SetOrientationDegrees(0)
        try:
            io.FootprintSave(str(lib), c)
        except Exception as e:  # noqa: BLE001
            print("  footprint save failed:", name, e)
    print("chain order (panel index):", info["chain"])


if __name__ == "__main__":
    main()
