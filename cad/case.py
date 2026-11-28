"""3D-printable parts for the meter -> case/stl/*.stl (+ preview PNGs in build/)

    uv run cad/case.py

Parts (nixie variant):
  tube_cap.stl     x8  holds one tube PCB + glass tube; its socket slot keys the orientation
  tray_left/right  x1  floor + walls + standoffs, split at the middle (each ~173 x 51 mm)
  lid_left/right   x1  top plate with a recess per tube, socket slots, mode-button hole;
                       print it TOP-FACE-DOWN (the STL is already flipped for printing)

The base PCB is the spine: 8 x M3 x 20 countersunk screws go lid -> PCB -> tray standoffs.

Vertical stack (z = 0 at the bottom of the TUBE PCB, the same frame as cad/variants.py):
   7.6   top of the tube cap            -3.8  lid top        -4.8  cap bottom (recess floor)
  -2.6   socket top (rises into the cap) -6.8 lid bottom     -11.1 base PCB top
 -12.7   base PCB bottom                 -27.0 tray floor top -29.0 case bottom
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np
from manifold3d import CrossSection, Manifold
from PIL import Image, ImageDraw
from shapely.geometry import Point, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
SEG = 96

# ---- stack -------------------------------------------------------------------------------
Z_CAP_TOP = 7.6
Z_LID_TOP = -3.8
Z_CAP_BOT = -4.8          # = lid recess floor
Z_LID_BOT = -6.8
Z_SOCKET_TOP = -2.6
SOCKET_H = 8.5
Z_PCB_TOP = Z_SOCKET_TOP - SOCKET_H   # -11.1
Z_PCB_BOT = Z_PCB_TOP - 1.6           # -12.7
Z_FLOOR_TOP = -27.0
Z_FLOOR_BOT = -29.0
WALL = 2.4
GAP = 1.0                 # PCB edge -> inner wall
TUBE_RECESS_D = 35.6
SOCKET_SLOT = (10.8, 3.2)
SCREW_D, CSK_D, CSK_DEPTH = 3.4, 6.4, 1.5
PILOT_D = 2.6             # M3 self-tapping into the standoffs
BOSS_R = 3.5


def cyl(r, z0, z1, x=0.0, y=0.0, r2=None):
    return Manifold.cylinder(z1 - z0, r, r if r2 is None else r2, SEG).translate((x, y, z0))


def cube(x0, y0, z0, x1, y1, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def rounded_rect(hx, hy, r, z0, z1):
    cs = CrossSection.square((2 * (hx - r), 2 * (hy - r)), True).offset(r, CrossSection.JoinType.Round if hasattr(CrossSection, "JoinType") else 1, 2.0, SEG)
    return Manifold.extrude(cs, z1 - z0).translate((0, 0, z0))


def poly_extrude(geom, z0, z1):
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    rings = []
    for pg in (orient(p, sign=1.0) for p in polys):  # CCW outside, CW holes (manifold's fill rule)
        rings.append([tuple(c) for c in pg.exterior.coords[:-1]])
        for it in pg.interiors:
            rings.append([tuple(c) for c in it.coords[:-1]])
    return Manifold.extrude(CrossSection(rings), z1 - z0).translate((0, 0, z0))


# ---- parts ----------------------------------------------------------------------------------

def tube_cap(v: dict, tinfo: dict) -> Manifold:
    d = v["derived"]
    R_out = d["base_od"] / 2
    R_bore = d["pcb_d"] / 2 + 0.2           # PCB + glass sit in this bore
    cap = cyl(R_out, Z_CAP_BOT, Z_CAP_TOP - 0.8) + cyl(R_out, Z_CAP_TOP - 0.8, Z_CAP_TOP, r2=R_out - 0.8)
    cap -= cyl(R_bore, 0.0, Z_CAP_TOP + 1)
    # cavity under the PCB for the LED bodies, caps and header plastic; elsewhere a ledge holds the PCB
    shapes = [Point(0, 0).buffer(14.0, 64)]
    for part in tinfo["parts"]:
        if not part["bottom"]:
            continue
        for pd in part["pads"]:
            (px, py), (w, h) = pd["pos"], pd["size"]
            shapes.append(box(px - w / 2, py - h / 2, px + w / 2, py + h / 2).buffer(0.4))
        x, y = part["pos"]
        if part["ref"].startswith("D"):
            shapes.append(box(x - 1.6, y - 1.4, x + 1.6, y + 1.4).buffer(0.4))
        elif part["ref"].startswith("C"):
            shapes.append(box(x - 1.0, y - 0.65, x + 1.0, y + 0.65).buffer(0.4))
        elif part["ref"].startswith("J"):
            shapes.append(box(x - 5.08, y - 1.27, x + 5.08, y + 1.27).buffer(0.3))
    cavity = unary_union(shapes).intersection(Point(0, 0).buffer(R_bore - 0.05, 64))
    cap -= poly_extrude(cavity, -2.6, 0.01)
    # socket slot through the floor (the socket rises into it: keys the tube's orientation)
    sx, sy = SOCKET_SLOT
    hy = d["header_y"]
    cap -= cube(-sx / 2, hy - sy / 2, Z_CAP_BOT - 1, sx / 2, hy + sy / 2, -2.5)
    return cap


def case_outline(binfo):
    bx, by = binfo["board"][0] / 2, binfo["board"][1] / 2
    return bx + GAP + WALL, by + GAP + WALL, bx + GAP, by + GAP


def tray(binfo) -> Manifold:
    ox, oy, ix, iy = case_outline(binfo)
    t = rounded_rect(ox, oy, 3.0, Z_FLOOR_BOT, Z_LID_BOT) - rounded_rect(ix, iy, 1.0, Z_FLOOR_TOP, Z_LID_BOT + 1)
    for x, y in binfo["holes"]:
        t += cyl(BOSS_R, Z_FLOOR_TOP - 0.5, Z_PCB_BOT, x, y)
        t -= cyl(PILOT_D / 2, Z_PCB_BOT - 11, Z_PCB_BOT + 1, x, y)
    # USB-C opening in the left wall (module hangs under the PCB, connector centred at y = 0)
    zc = Z_PCB_BOT - 2.5 - 1.0 - 1.6
    t -= cube(-ox - 1, -6.6, zc - 3.8, -ix + 0.5, 6.6, zc + 3.8)
    # four shallow pockets for stick-on rubber feet
    for x in (-ox + 14, ox - 14):
        for y in (-oy + 9, oy - 9):
            t -= cyl(5.2, Z_FLOOR_BOT - 1, Z_FLOOR_BOT + 0.6, x, y)
    return t


def lid(v: dict, binfo) -> Manifold:
    d = v["derived"]
    ox, oy, ix, iy = case_outline(binfo)
    m = rounded_rect(ox, oy, 3.0, Z_LID_BOT, Z_LID_TOP)
    # alignment rim just inside the tray walls
    m += rounded_rect(ix - 0.15, iy - 0.15, 1.0, Z_LID_BOT - 2.0, Z_LID_BOT) - rounded_rect(ix - 1.35, iy - 1.35, 0.5, Z_LID_BOT - 3, Z_LID_BOT + 0.1)
    pitch = d["tube_pitch"]
    sx, sy = SOCKET_SLOT
    for t_ in range(8):
        x = (t_ - 3.5) * pitch
        m -= cyl(TUBE_RECESS_D / 2, Z_CAP_BOT, Z_LID_TOP + 1, x, 0)
        m -= cube(x - sx / 2, d["header_y"] - sy / 2, Z_LID_BOT - 4, x + sx / 2, d["header_y"] + sy / 2, Z_LID_TOP + 1)
    for x, y in binfo["holes"]:
        m += cyl(BOSS_R, Z_PCB_TOP, Z_LID_BOT + 0.5, x, y)
        m -= cyl(SCREW_D / 2, Z_PCB_TOP - 1, Z_LID_TOP + 1, x, y)
        m -= cyl(SCREW_D / 2, Z_LID_TOP - CSK_DEPTH, Z_LID_TOP + 0.01, x, y, r2=CSK_D / 2)
    bx, by = binfo["button"]
    m -= cyl(2.1, Z_LID_BOT - 3, Z_LID_TOP + 1, bx, by)
    return m


def split(m: Manifold):
    left = m.trim_by_plane((-1, 0, 0), 0.0)   # keep x <= 0
    right = m.trim_by_plane((1, 0, 0), 0.0)   # keep x >= 0
    return left, right


# ---- output ------------------------------------------------------------------------------------

def mesh_arrays(m: Manifold):
    mesh = m.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)


def write_stl(m: Manifold, path: Path) -> None:
    v, f = mesh_arrays(m)
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    with open(path, "wb") as fh:
        fh.write(b"divergence-meter".ljust(80, b" "))
        fh.write(struct.pack("<I", len(f)))
        rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        rec["n"], rec["v"] = n, tri
        fh.write(rec.tobytes())


def render(meshes, path: Path, size=(1600, 900), view=(-0.55, -1.0, 0.75)) -> None:
    """Tiny flat-shaded painter's-algorithm renderer for preview PNGs."""
    vdir = np.array(view, float)
    vdir /= np.linalg.norm(vdir)
    up = np.array([0, 0, 1.0])
    right = np.cross(up, vdir)
    right /= np.linalg.norm(right)
    up2 = np.cross(vdir, right)
    light = np.array([-0.4, -0.6, 0.9])
    light /= np.linalg.norm(light)
    polys = []
    allpts = []
    for m, col in meshes:
        v, f = mesh_arrays(m)
        tri = v[f]
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        vis = nrm @ vdir > 0
        tri, nrm = tri[vis], nrm[vis]
        shade = 0.35 + 0.65 * np.clip(nrm @ light, 0, 1)
        sx, sy, dep = tri @ right, tri @ up2, (tri @ vdir).mean(axis=1)
        for i in range(len(tri)):
            polys.append((dep[i], np.stack([sx[i], sy[i]], 1), shade[i], col))
        allpts.append(np.stack([sx.ravel(), sy.ravel()], 1))
    pts = np.concatenate(allpts)
    lo, hi = pts.min(0), pts.max(0)
    W, H = size
    s = 0.92 * min(W / (hi[0] - lo[0]), H / (hi[1] - lo[1]))
    off = np.array([W, H]) / 2 - s * (lo + hi) / 2
    img = Image.new("RGB", size, (246, 247, 248))
    dr = ImageDraw.Draw(img)
    for dep, p, sh, col in sorted(polys, key=lambda t: t[0]):
        q = p * s + off
        q[:, 1] = H - q[:, 1]
        c = tuple(int(min(255, ch * sh)) for ch in col)
        dr.polygon([tuple(x) for x in q], fill=c)
    img.save(path)


def main() -> None:
    data = json.loads((ROOT / "build" / "variants.json").read_text())
    v = next(x for x in data["variants"] if x["id"] == "nixie")
    tinfo = json.loads((ROOT / "pcb" / "nixie" / "tube_info.json").read_text())
    binfo = json.loads((ROOT / "pcb" / "nixie" / "base_info.json").read_text())
    out = ROOT / "case" / "stl"
    out.mkdir(parents=True, exist_ok=True)

    cap = tube_cap(v, tinfo)
    tr = tray(binfo)
    ld = lid(v, binfo)
    trl, trr = split(tr)
    ldl, ldr = split(ld)
    flip = lambda m: m.rotate((180, 0, 0))  # lid prints top-face-down
    parts = {"tube_cap": cap.translate((0, 0, -Z_CAP_BOT)),
             "tray_left": trl.translate((0, 0, -Z_FLOOR_BOT)), "tray_right": trr.translate((0, 0, -Z_FLOOR_BOT)),
             "lid_left": flip(ldl).translate((0, 0, Z_LID_TOP)), "lid_right": flip(ldr).translate((0, 0, Z_LID_TOP))}
    report = []
    for name, m in parts.items():
        write_stl(m, out / f"{name}.stl")
        (x0, y0, z0, x1, y1, z1) = m.bounding_box()
        report.append(f"{name:11s} {x1 - x0:6.1f} x {y1 - y0:5.1f} x {z1 - z0:5.1f} mm   {m.volume() / 1000:6.1f} cm3   "
                      f"genus {m.genus()}")
    print("\n".join(report))

    # previews: assembled meter (lid + caps, glass omitted) and the cap close-up
    d = v["derived"]
    caps = [cap.translate(((t - 3.5) * d["tube_pitch"], 0, 0)) for t in range(8)]
    asm = [(tr, (90, 94, 102)), (ld, (120, 126, 136))] + [(c, (175, 180, 188)) for c in caps]
    render(asm, ROOT / "build" / "case_assembled.png")
    render([(cap, (180, 186, 194))], ROOT / "build" / "case_cap.png", (900, 700), (-0.45, -0.8, 1.0))
    render([(trl, (90, 94, 102))], ROOT / "build" / "case_tray_left.png", (1400, 700), (-0.3, -0.7, 1.0))
    (ROOT / "build" / "case.json").write_text(json.dumps({
        "outer": [2 * case_outline(binfo)[0], 2 * case_outline(binfo)[1]],
        "z": {"lid_top": Z_LID_TOP, "case_bottom": Z_FLOOR_BOT, "cap_bottom": Z_CAP_BOT, "pcb_top": Z_PCB_TOP},
    }, indent=1))


if __name__ == "__main__":
    main()
