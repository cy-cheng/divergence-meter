"""Laser-cutting files for every variant -> laser/<variant>/

    uv run cad/variants.py   # first, if you changed numbers
    uv run cad/laser.py

Colour convention (LightBurn / RDWorks / LaserCAD all map colours to layers):
    red   #FF0000  CUT              (hairline)
    blue  #0000FF  VECTOR ENGRAVE   (score the numeral strokes: low power, fast)
    black #000000  FILL ENGRAVE     (only in *_fill.svg: thicker raster strokes)
    green #00A000  NOTES            (labels - switch this layer OFF / not output)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import ezdxf
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from glyphs import glyph_mm, path_length

ROOT = Path(__file__).resolve().parent.parent
CUT, ENG, FILL, NOTE = "#FF0000", "#0000FF", "#000000", "#00A000"
SPACING = 2.0  # mm between parts
STROKE_FILL_W = 0.7  # mm, width of the raster-filled stroke variant


# ----------------------------------------------------------------------------- geometry

def panel_outline(v: dict, p: dict) -> list[tuple[float, float]]:
    """Closed outline of one panel in panel coords (x across, z up)."""
    d = v["derived"]
    z = d["z"]
    w2 = d["panel_w"] / 2
    tw2 = d["tab_w"] / 2
    tx = p["tab_x"]
    zb, zm, zc = z["tab_bot"], z["mask_top"], z["comb_bot"]
    zt = z["comb_top"] - 0.2
    return [
        (-w2, zm), (tx - tw2, zm), (tx - tw2, zb), (tx + tw2, zb), (tx + tw2, zm),
        (w2, zm), (w2, zc), (tx + tw2, zc), (tx + tw2, zt), (tx - tw2, zt), (tx - tw2, zc),
        (-w2, zc), (-w2, zm),
    ]


def panel_strokes(v: dict, p: dict) -> list[list[tuple[float, float]]]:
    d = v["derived"]
    x0 = -d["digit_w"] / 2
    z0 = d["z"]["digit_bot"]
    return [[(x0 + x, z0 + y) for x, y in path] for path in glyph_mm(p["symbol"], d["digit_w"], d["digit_h"])]


def rect(cx: float, cy: float, w: float, h: float) -> list[tuple[float, float]]:
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2),
            (cx - w / 2, cy + h / 2), (cx - w / 2, cy - h / 2)]


def circle(cx: float, cy: float, r: float, n: int = 96) -> list[tuple[float, float]]:
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]


def mask_plate(v: dict) -> list[list[tuple[float, float]]]:
    """Bottom light mask / comb (black acrylic). Plate coords: x across, y depth (+ back)."""
    d = v["derived"]
    t = v["panel_t"]
    disc = Polygon(circle(0, 0, d["mask_d"] / 2))
    # D-shape: cut the plate away over the header solder joints (pins + 1.4 mm)
    hy = d["header_y"]
    if math.hypot(d["header_x"][-1], hy) - 1.4 < d["mask_d"] / 2:
        big = d["mask_d"]
        keep = box(-big, -big, big, hy - 1.4) if d["header_side"] == "back" else box(-big, -big, hy - 1.4, big)
        disc = disc.intersection(keep)
    out = [list(disc.exterior.coords)]
    for p in d["panels"]:
        out.append(rect(p["tab_x"], p["y"], d["tab_w"] + 0.2, t + 0.15))
    return out


def comb_plate(v: dict) -> list[list[tuple[float, float]]]:
    d = v["derived"]
    t = v["panel_t"]
    out = [circle(0, 0, d["comb_d"] / 2)]
    for p in d["panels"]:
        out.append(rect(p["tab_x"], p["y"], d["tab_w"] + 0.2, t + 0.15))
    return out


# ----------------------------------------------------------------------------- SVG writer

class Sheet:
    def __init__(self) -> None:
        self.items: list[str] = []
        self.dxf = ezdxf.new("R2010", setup=True)
        self.dxf.units = ezdxf.units.MM
        for name, col in (("CUT", 1), ("ENGRAVE", 5), ("FILL", 7), ("NOTES", 3)):
            self.dxf.layers.add(name, color=col)
        self.msp = self.dxf.modelspace()
        self.maxx = self.maxy = 0.0

    def _track(self, pts) -> None:
        for x, y in pts:
            self.maxx, self.maxy = max(self.maxx, x), max(self.maxy, y)

    def poly(self, pts, color: str, layer: str, closed: bool = False) -> None:
        self._track(pts)
        d = "M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in pts) + (" Z" if closed else "")
        self.items.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="0.05"/>')
        self.msp.add_lwpolyline([(x, -y) for x, y in pts], close=closed, dxfattribs={"layer": layer})

    def filled(self, geom, layer: str = "FILL") -> None:
        polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        for pg in polys:
            rings = [pg.exterior, *pg.interiors]
            d = " ".join("M" + " L".join(f"{x:.3f},{y:.3f}" for x, y in r.coords) + " Z" for r in rings)
            self.items.append(f'<path d="{d}" fill="{FILL}" fill-rule="evenodd" stroke="none"/>')
            for r in rings:
                self._track(r.coords)
                self.msp.add_lwpolyline([(x, -y) for x, y in r.coords], close=True, dxfattribs={"layer": layer})

    def text(self, x: float, y: float, s: str, size: float = 3.0) -> None:
        self._track([(x + 0.6 * size * len(s), y + 0.3 * size)])
        self.items.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-family="monospace" font-size="{size}" fill="{NOTE}">{s}</text>'
        )
        self.msp.add_text(s, height=size * 0.7, dxfattribs={"layer": "NOTES"}).set_placement((x, -y))

    def save(self, path: Path, margin: float = 3.0) -> tuple[float, float]:
        w, h = self.maxx + margin, self.maxy + margin
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" '
            f'viewBox="0 0 {w:.2f} {h:.2f}">\n' + "\n".join(self.items) + "\n</svg>\n"
        )
        path.write_text(svg)
        self.dxf.saveas(path.with_suffix(".dxf"))
        return w, h


def place_panel(sheet: Sheet, v: dict, p: dict, ox: float, oy: float, fill: bool, label: str | None) -> None:
    """Draw one panel with its top-left bounding corner at (ox, oy) on an SVG (y-down) sheet."""
    d = v["derived"]
    ztop = d["z"]["comb_top"] - 0.2
    w2 = d["panel_w"] / 2

    def tf(pts):  # panel coords (x, z-up) -> sheet coords
        return [(ox + (x + w2), oy + (ztop - z)) for x, z in pts]

    sheet.poly(tf(panel_outline(v, p)), CUT, "CUT", closed=True)
    strokes = [tf(s) for s in panel_strokes(v, p)]
    if fill:
        geom = unary_union([LineString(s).buffer(STROKE_FILL_W / 2, quad_segs=6) for s in strokes])
        sheet.filled(geom)
    else:
        for s in strokes:
            sheet.poly(s, ENG, "ENGRAVE")
    if label:
        sheet.text(ox, oy + (ztop - d["z"]["tab_bot"]) + 4.5, label, 3.0)


def panel_block(sheet: Sheet, v: dict, ox: float, oy: float, fill: bool, tube_label: str = "") -> tuple[float, float]:
    d = v["derived"]
    pw = d["panel_w"]
    ph = d["z"]["comb_top"] - 0.2 - d["z"]["tab_bot"]
    for i, p in enumerate(d["panels"]):
        lab = f"{tube_label}{i}:{p['symbol']}"
        place_panel(sheet, v, p, ox + i * (pw + SPACING), oy, fill, lab)
    return len(d["panels"]) * (pw + SPACING), ph + 7.0


def plates_block(sheet: Sheet, v: dict, ox: float, oy: float, count: int) -> tuple[float, float]:
    d = v["derived"]
    dm, dc = d["mask_d"], d["comb_d"]
    step = max(dm, dc) + SPACING
    for k in range(count):
        for row, (plate, dia, name) in enumerate(((mask_plate(v), dm, "mask"), (comb_plate(v), dc, "comb"))):
            cx = ox + k * step + dia / 2
            cy = oy + row * (step + 6) + dia / 2
            for j, ring in enumerate(plate):
                # plate y (+ back) -> sheet y-down: back of the tube at the TOP of the drawing
                sheet.poly([(cx + x, cy - y) for x, y in ring], CUT, "CUT", closed=True)
            if k == 0:
                sheet.text(cx - dia / 2, cy + dia / 2 + 4.0, f"{name} (front = bottom of drawing)", 2.5)
    return count * step, 2 * (step + 6)


def main() -> None:
    data = json.loads((ROOT / "build" / "variants.json").read_text())
    report = []
    for v in data["variants"]:
        d = v["derived"]
        out = ROOT / "laser" / v["id"]
        out.mkdir(parents=True, exist_ok=True)

        for fill in (False, True):
            suffix = "_fill" if fill else ""
            # one tube
            s = Sheet()
            panel_block(s, v, 3, 3, fill)
            w1, h1 = s.save(out / f"panels_1tube{suffix}.svg")
            # full set of 8 tubes, 2 columns x 4 rows
            s = Sheet()
            bw = bh = 0.0
            for t in range(8):
                bw, bh = panel_block(s, v, 3 + (t % 2) * (len(d["panels"]) * (d["panel_w"] + SPACING) + 6),
                                     3 + (t // 2) * (d["z"]["comb_top"] - d["z"]["tab_bot"] + 9), fill, f"T{t + 1}.")
            w8, h8 = s.save(out / f"panels_set8{suffix}.svg")

        s = Sheet()
        plates_block(s, v, 3, 3, 8)
        wp, hp = s.save(out / "plates_set8.svg")

        eng_len = sum(path_length(glyph_mm(sym, d["digit_w"], d["digit_h"])) for sym in data["stack_order"])
        report.append(
            f"{v['id']:6s}  panels {d['panel_w']} x {d['z']['comb_top'] - 0.2 - d['z']['tab_bot']:.1f} mm "
            f"({v['panel_t']} mm clear acrylic); 1-tube sheet {w1:.0f}x{h1:.0f}, 8-tube sheet {w8:.0f}x{h8:.0f}; "
            f"plates ({v['mask_t']} mm black) {wp:.0f}x{hp:.0f}; engrave {eng_len:.0f} mm/tube"
        )
    print("\n".join(report))


if __name__ == "__main__":
    main()
