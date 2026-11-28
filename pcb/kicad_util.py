"""Shared helpers for the KiCad board generators.

These scripts use KiCad's own Python module, so run them with the SYSTEM python (not uv):
    python3 pcb/gen_tube_board.py
Coordinates are "design" millimetres: X right, Y up (= back of the meter), seen from the
TOP of the board.  K() maps them onto the KiCad sheet.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pcbnew as P

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))
import variants  # noqa: E402, F401  (used by the generators as ku.variants; standard library only)

MM = P.FromMM
_ORIGIN = [100.0, 100.0]  # where design (0, 0) sits on the KiCad sheet

W_SIG, W_PWR = 0.25, 0.4
VIA_D, VIA_DRILL = 0.6, 0.3

RULES = {  # JLCPCB 2-layer capabilities with margin
    "min_clearance": 0.15, "min_copper_edge_clearance": 0.2, "min_track_width": 0.2,
    "min_via_diameter": 0.5, "min_via_annular_width": 0.1, "min_through_hole_diameter": 0.3,
    "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0,
}


def start(seed: int, origin: tuple[float, float] = (100.0, 100.0)) -> None:
    """Call first in every generator: fixed UUIDs make the board files reproducible."""
    P.KIID.SeedGenerator(seed)
    _ORIGIN[:] = origin


def K(x: float, y: float) -> P.VECTOR2I:
    """Design coords (Y up) -> KiCad sheet coords (y down)."""
    return P.VECTOR2I(MM(_ORIGIN[0] + x), MM(_ORIGIN[1] - y))


def V(x: float, y: float) -> P.VECTOR2I:
    return P.VECTOR2I(MM(x), MM(y))


def dpos(item) -> tuple[float, float]:
    """KiCad position -> design coords."""
    p = item.GetPosition()
    return (round(P.ToMM(p.x) - _ORIGIN[0], 4), round(_ORIGIN[1] - P.ToMM(p.y), 4))


# ----------------------------------------------------------------------------- footprint building

def pad(fp, num, x, y, w, h, kind="smd", shape=P.PAD_SHAPE_ROUNDRECT, drill=0.0):
    pd = P.PAD(fp)
    pd.SetNumber(str(num))
    if kind == "smd":
        pd.SetAttribute(P.PAD_ATTRIB_SMD)
        pd.SetLayerSet(P.PAD.SMDMask())
    elif kind == "pth":
        pd.SetAttribute(P.PAD_ATTRIB_PTH)
        pd.SetLayerSet(P.PAD.PTHMask())
        pd.SetDrillSize(V(drill, drill))
    else:  # npth
        pd.SetAttribute(P.PAD_ATTRIB_NPTH)
        pd.SetLayerSet(P.PAD.UnplatedHoleMask())
        pd.SetDrillSize(V(drill, drill))
    pd.SetShape(shape)
    pd.SetSize(V(w, h))
    if shape == P.PAD_SHAPE_ROUNDRECT:
        pd.SetRoundRectRadiusRatio(0.2)
    pd.SetFPRelativePosition(V(x, y))
    fp.Add(pd)
    return pd


def line(parent, layer, x0, y0, x1, y1, w=0.12):
    s = P.PCB_SHAPE(parent)
    s.SetShape(P.SHAPE_T_SEGMENT)
    s.SetLayer(layer)
    s.SetStart(V(x0, y0))
    s.SetEnd(V(x1, y1))
    s.SetWidth(MM(w))
    parent.Add(s)
    return s


def box(parent, layer, x0, y0, x1, y1, w=0.05):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        line(parent, layer, *a, *b, w=w)


def ring(parent, layer, r, w=0.12):
    s = P.PCB_SHAPE(parent)
    s.SetShape(P.SHAPE_T_CIRCLE)
    s.SetLayer(layer)
    s.SetCenter(V(0, 0))
    s.SetEnd(V(r, 0))
    s.SetWidth(MM(w))
    parent.Add(s)
    return s


def footprint(board, lib_name, ref, value):
    fp = P.FOOTPRINT(board)
    fp.SetFPID(P.LIB_ID("divergence", lib_name))
    fp.SetReference(ref)
    fp.SetValue(value)
    for f in (fp.Reference(), fp.Value()):
        f.SetLayer(P.F_Fab)
        f.SetTextSize(V(0.6, 0.6))
        f.SetTextThickness(MM(0.1))
    return fp


# --- the footprints (all defined as seen from the component side) --------------------------

def fp_sk6812minie(board, led: dict, ref: str):
    """Reverse-mount LED: body in a cutout, lens through the board. Pads as in the datasheet's
    'recommended PCB' view: 1 VDD, 2 DOUT (left), 3 GND, 4 DIN (right)."""
    fp = footprint(board, "LED_SK6812MINI-E_ReverseMount", ref, "SK6812MINI-E")
    c = led["pad_inner"] + led["pad_len"] / 2
    dy = led["pad_dy"]
    for num, (sx, sy) in {1: (-1, -1), 2: (-1, 1), 3: (1, 1), 4: (1, -1)}.items():
        pad(fp, num, sx * c, sy * dy, led["pad_len"], led["pad_w"])
    cw, ch = led["cutout"]
    box(fp, P.Edge_Cuts, -cw / 2, -ch / 2, cw / 2, ch / 2, w=0.05)
    ox, oy = led["pad_outer"] + 0.1, ch / 2 + 0.1
    box(fp, P.F_CrtYd, -ox, -oy, ox, oy)
    box(fp, P.F_Fab, -1.6, -1.4, 1.6, 1.4, w=0.1)
    line(fp, P.F_Fab, 1.6, 0.9, 1.1, 1.4, w=0.1)  # package chamfer ("C角") = pin 3 GND corner
    return fp


def fp_0805(board, ref: str, value: str, kind: str = "C"):
    fp = footprint(board, f"{kind}_0805_HandSolder", ref, value)
    for num, sx in ((1, -1), (2, 1)):
        pad(fp, num, sx * 1.0375, 0, 1.175, 1.45)
    box(fp, P.F_CrtYd, -1.9, -0.95, 1.9, 0.95)
    box(fp, P.F_Fab, -1.0, -0.625, 1.0, 0.625, w=0.1)
    return fp


def fp_header(board, ref: str, value: str = "1x4 pin header 2.54"):
    """1x4 male header, centred. Pin 1 at +x here, so it is on the LEFT (top view) once the
    part is flipped to the bottom side."""
    fp = footprint(board, "PinHeader_1x04_P2.54_Centered", ref, value)
    for k in range(4):
        pad(fp, k + 1, 3.81 - k * 2.54, 0, 1.7, 1.7, kind="pth",
            shape=P.PAD_SHAPE_RECT if k == 0 else P.PAD_SHAPE_CIRCLE, drill=1.0)
    box(fp, P.F_CrtYd, -5.4, -1.6, 5.4, 1.6)
    box(fp, P.F_SilkS, -5.08, -1.27, 5.08, 1.27, w=0.12)
    return fp


def fp_socket(board, ref: str):
    """1x4 female socket on the top side: pin 1 on the left."""
    fp = footprint(board, "PinSocket_1x04_P2.54_Vertical", ref, "1x4 female socket 2.54, 8.5 mm")
    for k in range(4):
        pad(fp, k + 1, -3.81 + k * 2.54, 0, 1.7, 1.7, kind="pth",
            shape=P.PAD_SHAPE_RECT if k == 0 else P.PAD_SHAPE_CIRCLE, drill=1.0)
    box(fp, P.F_SilkS, -5.08, -1.27, 5.08, 1.27, w=0.12)
    box(fp, P.F_CrtYd, -5.4, -1.6, 5.4, 1.6)
    return fp


ESP_LEFT = ["IO5", "IO6", "IO7", "IO8", "IO9", "IO10", "IO20", "IO21"]  # USB-C up, component side
ESP_RIGHT = ["5V", "GND", "3V3", "IO4", "IO3", "IO2", "IO1", "IO0"]


def fp_supermini(board, ref: str):
    """ESP32-C3 SuperMini, 22.52 x 18 mm, rows 15.24 mm apart; USB-C toward -y.
    Pin order from the espboards.dev pinout. Pads are named after the pins."""
    fp = footprint(board, "ESP32-C3_SuperMini_THT", ref, "ESP32-C3 SuperMini")
    y0 = -(22.52 / 2 - 1.48)
    for k in range(8):
        y = y0 + k * 2.54
        pad(fp, ESP_LEFT[k], -7.62, y, 1.7, 1.7, kind="pth", shape=P.PAD_SHAPE_CIRCLE, drill=1.0)
        pad(fp, ESP_RIGHT[k], 7.62, y, 1.7, 1.7, kind="pth",
            shape=P.PAD_SHAPE_RECT if k == 0 else P.PAD_SHAPE_CIRCLE, drill=1.0)
    box(fp, P.F_Fab, -9, -11.26, 9, 11.26, w=0.1)
    box(fp, P.F_Fab, -4.5, -12.0, 4.5, -4.7, w=0.1)  # USB-C receptacle
    box(fp, P.F_SilkS, -9.1, -11.36, 9.1, 11.36, w=0.12)
    box(fp, P.F_CrtYd, -9.3, -12.3, 9.3, 11.6)
    return fp


def fp_sot23_5(board, ref: str, value: str):
    fp = footprint(board, "SOT-23-5_HandSolder", ref, value)
    for num, (x, y) in {1: (-0.95, 1.2), 2: (0, 1.2), 3: (0.95, 1.2), 4: (0.95, -1.2), 5: (-0.95, -1.2)}.items():
        pad(fp, num, x, y, 0.6, 1.25)
    box(fp, P.F_Fab, -1.45, -0.8, 1.45, 0.8, w=0.1)
    line(fp, P.F_SilkS, -1.6, 1.9, -1.0, 1.9, w=0.12)  # pin-1 mark
    box(fp, P.F_CrtYd, -1.8, -2.05, 1.8, 2.05)
    return fp


def fp_cp_radial(board, ref: str, value: str):
    fp = footprint(board, "CP_Radial_D8.0mm_P3.50mm", ref, value)
    pad(fp, 1, -1.75, 0, 1.6, 1.6, kind="pth", shape=P.PAD_SHAPE_RECT, drill=0.8)
    pad(fp, 2, 1.75, 0, 1.6, 1.6, kind="pth", shape=P.PAD_SHAPE_CIRCLE, drill=0.8)
    ring(fp, P.F_SilkS, 4.1)
    line(fp, P.F_SilkS, -3.4, -2.6, -2.4, -2.6)  # "+"
    line(fp, P.F_SilkS, -2.9, -3.1, -2.9, -2.1)
    box(fp, P.F_CrtYd, -4.3, -4.3, 4.3, 4.3)
    return fp


def fp_tact6(board, ref: str):
    """6x6 mm through-hole tactile switch. Pads sharing a number are joined inside the switch."""
    fp = footprint(board, "SW_Tactile_6x6_THT", ref, "6x6 tactile switch, 9.5 mm tall")
    for num, x, y in ((1, -3.25, -2.25), (1, 3.25, -2.25), (2, -3.25, 2.25), (2, 3.25, 2.25)):
        pad(fp, num, x, y, 1.8, 1.8, kind="pth", shape=P.PAD_SHAPE_CIRCLE, drill=1.0)
    box(fp, P.F_SilkS, -3.1, -3.1, 3.1, 3.1, w=0.12)
    box(fp, P.F_CrtYd, -4.4, -3.4, 4.4, 3.4)
    return fp


def fp_mount(board, ref: str):
    fp = footprint(board, "MountingHole_3.2mm_M3", ref, "M3")
    pad(fp, "", 0, 0, 3.2, 3.2, kind="npth", shape=P.PAD_SHAPE_CIRCLE, drill=3.2)
    ring(fp, P.F_CrtYd, 3.2, w=0.05)
    return fp


def fp_mousebite(board, ref: str, n: int = 3, pitch: float = 0.75, drill: float = 0.5):
    fp = footprint(board, "MouseBite", ref, "mousebite")
    for k in range(n):
        pad(fp, "", (k - (n - 1) / 2) * pitch, 0, drill, drill, kind="npth", shape=P.PAD_SHAPE_CIRCLE, drill=drill)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    return fp


# ----------------------------------------------------------------------------- board building

def new_board() -> P.BOARD:
    board = P.BOARD()
    ds = board.GetDesignSettings()
    ds.m_CopperEdgeClearance = MM(0.2)
    ds.m_HoleClearance = MM(0.2)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.15))
    nc.SetTrackWidth(MM(0.25))
    nc.SetViaDiameter(MM(0.6))
    nc.SetViaDrill(MM(0.3))
    board.SetCopperLayerCount(2)
    return board


class Nets:
    def __init__(self, board):
        self.board, self._nets = board, {}

    def __call__(self, name: str):
        if name not in self._nets:
            ni = P.NETINFO_ITEM(self.board, name)
            self.board.Add(ni)
            self._nets[name] = ni
        return self._nets[name]


def place(board, fp, x, y, rot=0.0, bottom=False):
    fp.SetPosition(K(x, y))
    board.Add(fp)
    if bottom:
        fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    return fp


def pp(fp, num) -> tuple[float, float]:
    """Design position of a pad (the first one with that number)."""
    return dpos(fp.FindPadByNumber(str(num)))


def setnet(fp, num, net) -> None:
    for pd in fp.Pads():
        if pd.GetNumber() == str(num):
            pd.SetNet(net)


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


def edge_circle(board, x, y, r):
    s = P.PCB_SHAPE(board)
    s.SetShape(P.SHAPE_T_CIRCLE)
    s.SetLayer(P.Edge_Cuts)
    s.SetCenter(K(x, y))
    s.SetEnd(K(x + r, y))
    s.SetWidth(MM(0.05))
    board.Add(s)
    return s


def edge_line(board, a, b):
    s = P.PCB_SHAPE(board)
    s.SetShape(P.SHAPE_T_SEGMENT)
    s.SetLayer(P.Edge_Cuts)
    s.SetStart(K(*a))
    s.SetEnd(K(*b))
    s.SetWidth(MM(0.05))
    board.Add(s)
    return s


def edge_arc(board, start, mid, end):
    s = P.PCB_SHAPE(board)
    s.SetShape(P.SHAPE_T_ARC)
    s.SetLayer(P.Edge_Cuts)
    s.SetWidth(MM(0.05))
    s.SetArcGeometry(K(*start), K(*mid), K(*end))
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


def zone(board, layer, net, outline, clearance=0.2, spoke=0.3, gap=0.25, min_w=0.2):
    z = P.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetPadConnection(P.ZONE_CONNECTION_THERMAL)
    z.SetLocalClearance(MM(clearance))
    z.SetMinThickness(MM(min_w))
    z.SetThermalReliefGap(MM(gap))
    z.SetThermalReliefSpokeWidth(MM(spoke))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in outline:
        ol.Append(K(x, y))
    board.Add(z)
    return z


def fill(board) -> None:
    board.BuildConnectivity()  # moved copies keep stale connectivity otherwise: fills dropped as islands
    P.ZONE_FILLER(board).Fill(board.Zones())


def dup(item):
    try:
        n = item.Duplicate(False)
    except TypeError:
        n = item.Duplicate()
    return n.Cast() if hasattr(n, "Cast") else n


# ----------------------------------------------------------------------------- output

def save(board, path: Path) -> None:
    """Save the board plus a .kicad_pro carrying the design rules (KiCad keeps them there)."""
    P.SaveBoard(str(path), board)
    pro = {
        "board": {"design_settings": {"rules": RULES}},
        "net_settings": {"classes": [{"name": "Default", "clearance": 0.15, "track_width": 0.25,
                                       "via_diameter": 0.6, "via_drill": 0.3, "wire_width": 6, "bus_width": 12,
                                       "schematic_color": "rgba(0, 0, 0, 0.000)", "pcb_color": "rgba(0, 0, 0, 0.000)",
                                       "line_style": 0, "priority": 2147483647,
                                       "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
                                       "microvia_diameter": 0.3, "microvia_drill": 0.1}],
                         "meta": {"version": 3}},
        "meta": {"filename": path.with_suffix(".kicad_pro").name, "version": 1},
    }
    path.with_suffix(".kicad_pro").write_text(json.dumps(pro, indent=2) + "\n")


def drc(path: Path) -> tuple[int, int, str]:
    """(violations, unconnected, summary) from `kicad-cli pcb drc`; the report goes to build/."""
    rpt = ROOT / "build" / "drc" / (path.stem + ".json")
    rpt.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-error", "-o", str(rpt), str(path)],
                   capture_output=True, text=True)
    j = json.loads(rpt.read_text())
    v, u = j.get("violations", []), j.get("unconnected_items", [])
    kinds: dict[str, int] = {}
    for x in v:
        kinds[x["type"]] = kinds.get(x["type"], 0) + 1
    return len(v), len(u), f"{len(v)} violations {kinds or ''}, {len(u)} unconnected".replace("  ", " ")


def board_info(board) -> dict:
    """Parts with their real pad positions, and the netlist: what the other generators
    (case, diagrams, checks) need from a board."""
    parts, nets = [], {}
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        if fp.GetReference().startswith(("MB", "H")):
            continue
        pads = []
        for pd in fp.Pads():
            pads.append({"num": pd.GetNumber(), "net": pd.GetNetname(), "pos": list(dpos(pd)),
                         "size": [round(P.ToMM(pd.GetSize().x), 3), round(P.ToMM(pd.GetSize().y), 3)],
                         "drill": round(P.ToMM(pd.GetDrillSize().x), 3)})
            if pd.GetNetname():
                key = f"{fp.GetReference()}.{pd.GetNumber()}"
                if key not in nets.setdefault(pd.GetNetname(), []):
                    nets[pd.GetNetname()].append(key)
        parts.append({"ref": fp.GetReference(), "value": fp.GetValue(), "pos": list(dpos(fp)),
                      "rot": fp.GetOrientationDegrees(), "bottom": fp.IsFlipped(), "pads": pads})
    return {"parts": parts, "nets": {k: sorted(v) for k, v in sorted(nets.items())}}


def save_footprints(board, lib: Path) -> None:
    """Write each distinct footprint of the board into the project library (for hand edits)."""
    lib.mkdir(exist_ok=True)
    io = P.PCB_IO_MGR.FindPlugin(P.PCB_IO_MGR.KICAD_SEXP)
    seen = set()
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        name = str(fp.GetFPID().GetLibItemName())
        if name in seen or name == "MouseBite":
            continue
        seen.add(name)
        c = dup(fp)
        if c.IsFlipped():
            c.Flip(c.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        c.SetPosition(V(0, 0))
        c.SetOrientationDegrees(0)
        c.SetReference("REF**")
        io.FootprintSave(str(lib), c)
