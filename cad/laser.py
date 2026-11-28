"""Laser-cutting files, one set per sheet material -> fab/laser/

    uv run cad/laser.py                 # the recommended build -> fab/laser/
    uv run cad/laser.py --variant jar   # another container     -> build/alt/jar/laser/

    clear-<t>mm_1tube.svg|dxf     11 numeral panels + the top disc of ONE tube (test cut first)
    clear-<t>mm_4tubes.svg|dxf    the same for four tubes (run it twice for a meter)
    clear-*_fill.svg|dxf          same sheets, numerals as filled strokes (raster engrave)
    black-<t>mm_1tube.svg|dxf     light mask + comb of one tube
    black-<t>mm_8tubes.svg|dxf    masks + combs for a whole meter

Colour convention (LightBurn / RDWorks / LaserCAD all map colours to layers):
    red   #FF0000  CUT              (hairline)
    blue  #0000FF  VECTOR ENGRAVE   (score a line: low power, fast)
    black #000000  FILL ENGRAVE     (only in *_fill files: raster)
    green #00A000  NOTES            (labels - switch this layer OFF / not output)
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import ezdxf
from ezdxf import options as dxf_options
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import variants
from glyphs import glyph_mm, path_length

ROOT = Path(__file__).resolve().parent.parent
CUT, ENG, FILL, NOTE = "#FF0000", "#0000FF", "#000000", "#00A000"
SPACING = 2.0  # mm between parts
SLOT_EXTRA = (0.2, 0.15)  # slot = tab width + 0.2, panel thickness + 0.15 (before kerf)
NOTCH_R = 0.7  # orientation notches on the plates

dxf_options.write_fixed_meta_data_for_testing = True  # no timestamps/GUIDs: clean git diffs


def fill_stroke_w(v: dict) -> float:
    """Stroke width of the raster-engraved numerals: 2 % of the numeral height, at least 0.7 mm."""
    return round(max(0.7, 0.02 * v["derived"]["digit_h"]), 2)


# ----------------------------------------------------------------------------- geometry

def panel_outline(v: dict, p: dict) -> list[tuple[float, float]]:
    """Closed outline of one panel in panel coords (x across, z up).

    Bottom tab: drops through the mask into the LED cutout (the light inlet).
    Top tab: sits in the comb slot.  Both tabs are in the panel's own LED column."""
    d = v["derived"]
    z = d["z"]
    w2 = d["panel_w"] / 2
    tw2 = d["tab_w"] / 2
    tx = p["tab_x"]
    zb, zm, zs, zt = z["tab_bot"], z["mask_top"], z["shoulder"], z["panel_top"]
    return [
        (-w2, zm), (tx - tw2, zm), (tx - tw2, zb), (tx + tw2, zb), (tx + tw2, zm),
        (w2, zm), (w2, zs), (tx + tw2, zs), (tx + tw2, zt), (tx - tw2, zt), (tx - tw2, zs),
        (-w2, zs), (-w2, zm),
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


def _slots(v: dict) -> list[list[tuple[float, float]]]:
    d = v["derived"]
    return [rect(p["tab_x"], p["y"], d["tab_w"] + SLOT_EXTRA[0], v["panel_t"] + SLOT_EXTRA[1]) for p in d["panels"]]


def _notched(disc: Polygon, r: float) -> Polygon:
    """Two edge notches: one at the FRONT, one 50 degrees to its right (seen from above).
    The slot pattern is not symmetric, so the pair shows both which way is front and
    which face is up."""
    for ang in (-90.0, -40.0):
        a = math.radians(ang)
        disc = disc.difference(Point(r * math.cos(a), r * math.sin(a)).buffer(NOTCH_R, 12))
    return disc


def slot_labels(v: dict) -> list[list[tuple[float, float]]]:
    """Tiny numerals scored beside each slot: which panel goes where."""
    d = v["derived"]
    w, h = 1.3, min(2.2, d["pitch"] * len(d["led_col_x"]) - 1.6)
    out = []
    for p in d["panels"]:
        side = 1 if p["tab_x"] >= 0 else -1
        cx = p["tab_x"] + side * (d["tab_w"] / 2 + SLOT_EXTRA[0] + 0.9 + w / 2)
        if p["symbol"] == ".":
            out.append(circle(cx, p["y"] - h / 2 + 0.3, 0.3, 12))
            continue
        out += [[(cx - w / 2 + x, p["y"] - h / 2 + y) for x, y in path] for path in glyph_mm(p["symbol"], w, h)]
    return out


def mask_plate(v: dict) -> tuple[list, list]:
    """Light mask on the tube PCB (black acrylic): (cuts, engraves).
    Plate coords: x across, y depth (+ back)."""
    d = v["derived"]
    r = d["mask_d"] / 2
    disc = _notched(Polygon(circle(0, 0, r)), r)
    # D-shape: cut the plate away over the header's solder joints (pins + 1.4 mm)
    hy = d["header_y"]
    if math.hypot(d["header_x"][-1], hy) - 1.4 < r:
        keep = box(-2 * r, -2 * r, 2 * r, hy - 1.4) if d["header_side"] == "back" else box(-2 * r, -2 * r, hy - 1.4, 2 * r)
        disc = disc.intersection(keep)
    return [list(disc.exterior.coords)] + _slots(v), slot_labels(v)


def comb_plate(v: dict) -> tuple[list, list]:
    """Top comb (black acrylic): holds the panel tops.  Glued under the top disc on plug tops."""
    r = v["derived"]["comb_d"] / 2
    return [list(_notched(Polygon(circle(0, 0, r)), r).exterior.coords)] + _slots(v), []


def top_disc(v: dict) -> tuple[list, list] | None:
    """Plug tops only.  The scored ring shows where the comb is glued."""
    d = v["derived"]
    if not d["top_disc_d"]:
        return None
    return [circle(0, 0, d["top_disc_d"] / 2)], [circle(0, 0, d["comb_d"] / 2)]


# ----------------------------------------------------------------------------- SVG + DXF writer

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

    def plate(self, cx: float, cy: float, cuts: list, engraves: list) -> None:
        """A round plate at (cx, cy); plate y (+ back) points UP on the sheet."""
        for ring in engraves:
            self.poly([(cx + x, cy - y) for x, y in ring], ENG, "ENGRAVE")
        for ring in cuts:
            self.poly([(cx + x, cy - y) for x, y in ring], CUT, "CUT", closed=True)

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
    ztop = d["z"]["panel_top"]
    w2 = d["panel_w"] / 2

    def tf(pts):  # panel coords (x, z-up) -> sheet coords
        return [(ox + (x + w2), oy + (ztop - z)) for x, z in pts]

    sheet.poly(tf(panel_outline(v, p)), CUT, "CUT", closed=True)
    strokes = [tf(s) for s in panel_strokes(v, p)]
    if fill:
        sheet.filled(unary_union([LineString(s).buffer(fill_stroke_w(v) / 2, quad_segs=6) for s in strokes]))
    else:
        for s in strokes:
            sheet.poly(s, ENG, "ENGRAVE")
    if label:
        sheet.text(ox, oy + d["panel_h"] + 4.5, label, 3.0)


def tube_block(sheet: Sheet, v: dict, ox: float, oy: float, fill: bool, tag: str = "") -> tuple[float, float]:
    """Everything one tube needs from the CLEAR sheet: 11 panels in two rows (6 + 5) and,
    for plug tops, the top disc beside the short row.  Returns the block size."""
    d = v["derived"]
    step_x, step_y = d["panel_w"] + SPACING, d["panel_h"] + 9.0
    per_row = math.ceil(len(d["panels"]) / 2)
    for i, p in enumerate(d["panels"]):
        place_panel(sheet, v, p, ox + (i % per_row) * step_x, oy + (i // per_row) * step_y, fill,
                    f"{tag}{i}:{p['symbol']}")
    width = per_row * step_x
    td = top_disc(v)
    if td:
        r = d["top_disc_d"] / 2
        used = (len(d["panels"]) - per_row) * step_x
        sheet.plate(ox + used + r + 1.0, oy + step_y + r, *td)
        sheet.text(ox + used + 1.0, oy + step_y + 2 * r + 4.5, f"{tag}top", 3.0)
        width = max(width, used + 2 * r + 1.0 + SPACING)
    return width, 2 * step_y


def black_sheet(v: dict, count: int, per_row: int) -> Sheet:
    d = v["derived"]
    s = Sheet()
    step = max(d["mask_d"], d["comb_d"]) + SPACING
    rows = math.ceil(count / per_row)
    kinds = [("mask: sits on the tube PCB, scored numerals up", mask_plate(v)),
             ("comb: holds the panel tops" + (", glue under the top disc" if d["top_disc_d"] else ""), comb_plate(v))]
    y = 3.0
    for name, (cuts, engraves) in kinds:
        for k in range(count):
            s.plate(3 + (k % per_row) * step + step / 2, y + (k // per_row) * step + step / 2, cuts, engraves)
        y += rows * step
        s.text(3, y + 2.5, f"{name}. Notches: front + front-right, seen from above.", 2.5)
        y += 7.0
    return s


def generate(v: dict, out: Path) -> str:
    d = v["derived"]
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("*.svg")) + list(out.glob("*.dxf")):
        old.unlink()
    clear, black = f"clear-{v['panel_t']:g}mm", f"black-{v['mask_t']:g}mm"
    for fill in (False, True):
        suffix = "_fill" if fill else ""
        s = Sheet()
        bw, bh = tube_block(s, v, 3, 3, fill)
        w1, h1 = s.save(out / f"{clear}_1tube{suffix}.svg")
        s = Sheet()
        for t in range(4):
            tube_block(s, v, 3 + (t % 2) * (bw + 4), 3 + (t // 2) * bh, fill, f"T{t + 1}.")
        w4, h4 = s.save(out / f"{clear}_4tubes{suffix}.svg")
    wb1, hb1 = black_sheet(v, 1, 1).save(out / f"{black}_1tube.svg")
    wb8, hb8 = black_sheet(v, 8, 4).save(out / f"{black}_8tubes.svg")
    eng_len = sum(path_length(glyph_mm(p["symbol"], d["digit_w"], d["digit_h"])) for p in d["panels"])
    return (f"{v['id']}: panels {d['panel_w']} x {d['panel_h']} mm; {clear} 1 tube {w1:.0f}x{h1:.0f}, "
            f"4 tubes {w4:.0f}x{h4:.0f}; {black} 8 tubes {wb8:.0f}x{hb8:.0f}; "
            f"engrave {eng_len:.0f} mm/tube (fill stroke {fill_stroke_w(v)} mm)")


def out_dir(v: dict) -> Path:
    return ROOT / "fab" / "laser" if v["recommended"] else ROOT / "build" / "alt" / v["id"] / "laser"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--variant", default=None, help="variant id (default: the recommended one)")
    a = ap.parse_args()
    v = variants.get(a.variant)
    print(generate(v, out_dir(v)))


if __name__ == "__main__":
    main()
