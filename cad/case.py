"""3D-printable parts -> fab/print/*.stl  (+ preview images in docs/img/)

    uv run cad/case.py

    tube_cap.stl           x8  holds one tube board and its tube; sits in a countersunk lid hole
    lid_left/mid/right.stl x1  top of the case: flat plate with 8 countersunk holes. Already
                               turned upside-down for printing (flat top face on the bed)
    tray_left/mid/right    x1  floor, walls and screw posts

The base board is the spine: 12 M3 x 20 countersunk screws go lid -> board -> tray posts,
which also holds the three sections of each shell in line.  No supports are needed.

Vertical stack, z = 0 at the bottom of the tube board (the frame of cad/variants.py):
    10.6  top of the cap             -3.6  lid top           -4.8  cap bottom
    -2.6  socket top (in the cap)    -6.6  lid bottom       -11.1  base board top
   -12.7  base board bottom         -27.0  tray floor       -29.0  underside
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold
from PIL import Image, ImageDraw

import variants

ROOT = Path(__file__).resolve().parent.parent
SEG = 128

SEAT = 1.2  # the cap's chamfered foot sinks this far into the lid
LID_T = 3.0
SOCKET_TOP = -2.6  # just under the header's 2.54 mm plastic
SOCKET_H = 8.5
BOARD_T = 1.6
UNDER = 14.3  # room below the base board: module on its headers, 12 mm tall capacitor
FLOOR_T = 2.0
WALL, GAP = 2.4, 1.0  # tray wall; board edge -> wall
SLOT = (10.8, 3.2)  # socket opening in the cap floor
BORE_PLAY = 0.25  # cap bore radius = tube radius + this
RIB_GRIP = 0.10  # crush ribs stand this far inside the nominal tube radius
SCREW_D, CSK_D, CSK_DEPTH, PILOT_D, POST_R = 3.4, 6.4, 1.5, 2.6, 3.5
BUTTON_HOLE_D = 4.4
USB_W, USB_H = 13.2, 7.6


def cyl(r, z0, z1, x=0.0, y=0.0, r2=None):
    return Manifold.cylinder(z1 - z0, r, r if r2 is None else r2, SEG).translate((x, y, z0))


def cube(x0, y0, z0, x1, y1, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def slab(hx, hy, r, z0, z1):
    """Rounded rectangle, centred, from z0 to z1."""
    cs = CrossSection.square((2 * (hx - r), 2 * (hy - r)), True).offset(r, JoinType.Round, 2.0, SEG)
    return Manifold.extrude(cs, z1 - z0).translate((0, 0, z0))


class Stack:
    def __init__(self, v: dict, binfo: dict):
        z = v["derived"]["z"]
        self.cap_top, self.cap_bot = z["base_top"], z["base_bot"]
        self.lid_top = self.cap_bot + SEAT
        self.lid_bot = self.lid_top - LID_T
        self.pcb_top = SOCKET_TOP - SOCKET_H
        self.pcb_bot = self.pcb_top - BOARD_T
        self.floor_top = self.pcb_bot - UNDER
        self.floor_bot = self.floor_top - FLOOR_T
        bx, by = binfo["board"][0] / 2, binfo["board"][1] / 2
        self.ix, self.iy = bx + GAP, by + GAP
        self.ox, self.oy = self.ix + WALL, self.iy + WALL


# ----------------------------------------------------------------------------- parts

def tube_cap(v: dict, tinfo: dict, s: Stack) -> Manifold:
    d = v["derived"]
    r_out, r_bore, r_tube = d["base_od"] / 2, v["tube_od"] / 2 + BORE_PLAY, v["tube_od"] / 2
    assert d["pcb_d"] / 2 < r_tube - RIB_GRIP, "the tube board must pass the crush ribs"
    # everything under the tube board must clear the ledge it rests on
    reach = 0.0
    for part in tinfo["parts"]:
        for pd in part["pads"]:
            reach = max(reach, math.hypot(abs(pd["pos"][0]) + pd["size"][0] / 2, abs(pd["pos"][1]) + pd["size"][1] / 2))
    r_cav = reach + 0.8
    assert d["pcb_d"] / 2 - r_cav >= 1.5, "ledge under the tube board is too narrow"
    profile = [(0, s.cap_bot), (r_out - SEAT, s.cap_bot), (r_out, s.cap_bot + SEAT),
               (r_out, s.cap_top - 0.8), (r_out - 0.8, s.cap_top), (0, s.cap_top)]
    cap = Manifold.revolve(CrossSection([profile]), SEG)
    cap -= cyl(r_bore, 0.0, s.cap_top + 1)  # board and tube drop in from the top
    cap -= cyl(r_cav, SOCKET_TOP, 0.01)  # room for the LEDs, capacitors and header plastic
    sx, sy = SLOT
    hy = d["header_y"]
    cap -= cube(-sx / 2, hy - sy / 2, s.cap_bot - 1, sx / 2, hy + sy / 2, SOCKET_TOP + 0.01)  # socket + pins
    # three crush ribs grip the tube above the board; the top 1.4 mm is a lead-in
    z0, z1 = d["z"]["pcb_top"] + 0.8, s.cap_top - 0.6
    for ang in (30, 150, 270):
        for (za, zb, grip) in ((z0, z1 - 1.4, RIB_GRIP), (z1 - 1.4, z1, -0.1)):
            rib = cube(r_tube - grip, -0.5, za, r_bore + 0.4, 0.5, zb).rotate((0, 0, ang))
            cap += rib
    return cap


def lid(v: dict, binfo: dict, s: Stack) -> Manifold:
    d = v["derived"]
    r_out = d["base_od"] / 2
    m = slab(s.ox, s.oy, 3.0, s.lid_bot, s.lid_top)
    # alignment rim just inside the tray walls
    m += slab(s.ix - 0.15, s.iy - 0.15, 1.0, s.lid_bot - 2.0, s.lid_bot) - slab(s.ix - 1.35, s.iy - 1.35, 0.5, s.lid_bot - 3, s.lid_bot + 0.1)
    for x, y in binfo["holes"]:
        m += cyl(POST_R, s.pcb_top, s.lid_bot + 0.5, x, y)
    for x, _ in binfo["sockets"]:  # countersunk seat: the cap centres itself, and it prints without bridges
        m -= cyl(r_out - SEAT + 0.15, s.lid_bot - 3, s.lid_top + 1, x, 0)
        m -= cyl(r_out - SEAT + 0.15, s.lid_top - SEAT, s.lid_top + 0.01, x, 0, r2=r_out + 0.15)
    for x, y in binfo["holes"]:
        m -= cyl(SCREW_D / 2, s.pcb_top - 1, s.lid_top + 1, x, y)
        m -= cyl(SCREW_D / 2, s.lid_top - CSK_DEPTH, s.lid_top + 0.01, x, y, r2=CSK_D / 2)
    bx, by = binfo["button"]
    m -= cyl(BUTTON_HOLE_D / 2, s.lid_bot - 3, s.lid_top + 1, bx, by)
    return m


def tray(binfo: dict, s: Stack) -> Manifold:
    t = slab(s.ox, s.oy, 3.0, s.floor_bot, s.lid_bot) - slab(s.ix, s.iy, 1.0, s.floor_top, s.lid_bot + 1)
    for x, y in binfo["holes"]:
        t += cyl(POST_R, s.floor_top - 0.5, s.pcb_bot, x, y)
        t -= cyl(PILOT_D / 2, s.pcb_bot - 12, s.pcb_bot + 1, x, y)
    # USB-C opening: the module hangs under the board on 2.5 mm header plastic, connector below it
    zc = s.pcb_bot - 2.5 - 1.0 - 1.6
    my = binfo["module"]["y"]
    t -= cube(-s.ox - 1, my - USB_W / 2, zc - USB_H / 2, -s.ix + 0.5, my + USB_W / 2, zc + USB_H / 2)
    return t


def split(m: Manifold, seams: list[float]) -> list[Manifold]:
    """Cut at each seam (planes x = const), left to right."""
    parts, rest = [], m
    for x in sorted(seams):
        parts.append(rest.trim_by_plane((-1, 0, 0), -x))  # keep X <= x
        rest = rest.trim_by_plane((1, 0, 0), x)  # keep X >= x
    return parts + [rest]


# ----------------------------------------------------------------------------- output

def mesh_arrays(m: Manifold):
    mesh = m.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)


def write_stl(m: Manifold, path: Path) -> None:
    v, f = mesh_arrays(m)
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as fh:
        fh.write(b"divergence-meter".ljust(80, b" "))
        fh.write(struct.pack("<I", len(f)))
        fh.write(rec.tobytes())


def render(meshes, path: Path, size=(1600, 800), view=(-0.5, -1.0, 0.7)) -> None:
    """Small flat-shaded painter's-algorithm renderer for the preview images."""
    vdir = np.array(view, float)
    vdir /= np.linalg.norm(vdir)
    right = np.cross([0, 0, 1.0], vdir)
    right /= np.linalg.norm(right)
    up = np.cross(vdir, right)
    light = np.array([-0.4, -0.6, 0.9])
    light /= np.linalg.norm(light)
    polys, pts = [], []
    for m, col in meshes:
        v, f = mesh_arrays(m)
        tri = v[f]
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        vis = nrm @ vdir > 0
        tri, nrm = tri[vis], nrm[vis]
        shade = 0.35 + 0.65 * np.clip(nrm @ light, 0, 1)
        sx, sy, dep = tri @ right, tri @ up, (tri @ vdir).mean(axis=1)
        for i in range(len(tri)):
            polys.append((dep[i], np.stack([sx[i], sy[i]], 1), shade[i], col))
        pts.append(np.stack([sx.ravel(), sy.ravel()], 1))
    pts = np.concatenate(pts)
    lo, hi = pts.min(0), pts.max(0)
    W, H = size
    k = 0.92 * min(W / (hi[0] - lo[0]), H / (hi[1] - lo[1]))
    off = np.array([W, H]) / 2 - k * (lo + hi) / 2
    img = Image.new("RGB", size, (246, 247, 248))
    dr = ImageDraw.Draw(img)
    for _, p, sh, col in sorted(polys, key=lambda t: t[0]):
        q = p * k + off
        q[:, 1] = H - q[:, 1]
        dr.polygon([tuple(x) for x in q], fill=tuple(int(min(255, c * sh)) for c in col))
    img.save(path, optimize=True)


def summary(v: dict | None = None) -> dict:
    """Outer size and levels of the case, for the viewer and the docs."""
    v = v or variants.get()
    binfo = json.loads((ROOT / "pcb" / "base_info.json").read_text())
    s = Stack(v, binfo)
    return {"outer": [2 * s.ox, 2 * s.oy, s.lid_top - s.floor_bot],
            "z": {"lid_top": s.lid_top, "lid_bot": s.lid_bot, "pcb_top": s.pcb_top, "floor_bot": s.floor_bot},
            "seams": binfo["seams"], "screws": len(binfo["holes"])}


def main() -> None:
    v = variants.get()
    d = v["derived"]
    tinfo = json.loads((ROOT / "pcb" / "tube_info.json").read_text())
    binfo = json.loads((ROOT / "pcb" / "base_info.json").read_text())
    s = Stack(v, binfo)
    out = ROOT / "fab" / "print"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.stl"):
        old.unlink()

    cap, ld, tr = tube_cap(v, tinfo, s), lid(v, binfo, s), tray(binfo, s)
    names = ["left", "mid", "right"] if len(binfo["seams"]) == 2 else [f"part{i + 1}" for i in range(len(binfo["seams"]) + 1)]
    parts = {"tube_cap": cap.translate((0, 0, -s.cap_bot))}
    for name, seg in zip(names, split(tr, binfo["seams"])):
        parts[f"tray_{name}"] = seg.translate((0, 0, -s.floor_bot))
    for name, seg in zip(names, split(ld, binfo["seams"])):
        parts[f"lid_{name}"] = seg.rotate((180, 0, 0)).translate((0, 0, s.lid_top))  # top face on the bed
    for name, m in parts.items():
        assert m.status().name == "NoError" and m.volume() > 0, name
        write_stl(m, out / f"{name}.stl")
        x0, y0, z0, x1, y1, z1 = m.bounding_box()
        print(f"{name:11s} {x1 - x0:6.1f} x {y1 - y0:5.1f} x {z1 - z0:5.1f} mm   {m.volume() / 1000:6.1f} cm3")

    img = ROOT / "docs" / "img"
    img.mkdir(parents=True, exist_ok=True)
    caps = [cap.translate((x, 0, 0)) for x, _ in binfo["sockets"]]
    render([(tr, (86, 90, 98)), (ld, (118, 124, 134))] + [(c, (176, 181, 189)) for c in caps], img / "case_assembled.png")
    render([(cap, (180, 186, 194))], img / "case_cap.png", (900, 640), (-0.45, -0.8, 1.0))
    ex = [(seg.translate((i * 14.0, 0, 0)), (86, 90, 98)) for i, seg in enumerate(split(tr, binfo["seams"]))]
    ex += [(seg.translate((i * 14.0, 0, 26.0)), (118, 124, 134)) for i, seg in enumerate(split(ld, binfo["seams"]))]
    render(ex, img / "case_sections.png")
    print(f"case {2 * s.ox:.1f} x {2 * s.oy:.1f} x {s.lid_top - s.floor_bot:.1f} mm, "
          f"{len(binfo['holes'])} screws, {d['tube_pitch']} mm between tubes")


if __name__ == "__main__":
    main()
