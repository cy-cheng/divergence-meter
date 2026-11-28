"""Single source of truth for divergence-meter tube geometry.

Every other generator (laser SVG/DXF, KiCad board, 3D viewer) reads the JSON this
script writes to build/variants.json, so change numbers HERE, then re-run:

    uv run cad/variants.py

Coordinate system (all mm), shared by every generator:
    X  across the digit (panel width), + = right when looking at the meter
    Y  depth through the panel stack,  - = front (viewer side), + = back
    Z  height,                          0 = bottom face of the tube PCB

Panel 0 is the FRONT panel, panel N-1 the back one.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Front-to-back order of the symbols in each tube.  Light strokes in front,
# heavy (8, 0) at the back so they obscure the others least.  The decimal point
# sits in front: it is tiny and lives in the lower-right corner.
STACK_ORDER = [".", "1", "7", "4", "2", "3", "5", "9", "6", "0", "8"]


@dataclass
class Led:
    part: str
    mount: str  # "reverse": LED under the PCB shining up through a cutout; "top": normal SMD
    body: tuple[float, float]  # X, Y size of the package
    cutout: tuple[float, float] | None  # PCB cutout (reverse mount only)
    pad_inner: float  # |X| where the pads start (from LED centre)
    pad_len: float  # pad length along X
    pad_w: float  # pad width along Y
    pad_dy: float  # pad centres at Y = +/- pad_dy
    hand_solder: bool
    lcsc: str
    note: str = ""

    @property
    def pad_outer(self) -> float:
        return self.pad_inner + self.pad_len

    @property
    def keepout_y(self) -> float:
        """Smallest Y spacing allowed between two LEDs in the same column."""
        if self.mount == "reverse":
            return self.cutout[1] + 0.9  # 0.9 mm FR4 web between cutouts
        return self.body[1] + 0.35


SK6812MINI_E = Led(
    part="SK6812MINI-E",
    mount="reverse",
    body=(3.2, 2.8),
    cutout=(3.4, 3.0),
    pad_inner=1.95,  # 0.25 mm copper-to-cutout
    pad_len=1.8,  # datasheet recommended length; lead tip at 2.94
    pad_w=0.82,
    pad_dy=0.75,
    hand_solder=True,
    lcsc="C5149201",
    note="Reverse-mount: soldered on the PCB underside, lens shines up through a cutout. "
    "Gull-wing leads, easy with an iron. Datasheet: Opsco SK6812MINI-E rev04.",
)

WS2812B_2020 = Led(
    part="WS2812B-2020",
    mount="top",
    body=(2.0, 2.0),
    cutout=None,
    pad_inner=0.2,
    pad_len=0.7,
    pad_w=0.7,
    pad_dy=0.55,
    hand_solder=False,
    lcsc="C965555",
    note="2x2 mm top-mount, pads under the body: needs JLCPCB SMT assembly or hot air + stencil.",
)


@dataclass
class Variant:
    id: str
    name: str
    summary: str
    container: str
    container_source: str
    # glass
    glass_od: float
    glass_wall: float  # ASSUMED until measured with calipers
    glass_len: float  # rim to outside of the closed end
    glass_top: str  # "round" or "flat"
    glass_end_t: float  # flat-end thickness (flat tops)
    glass_rim_z: float  # Z of the open rim (it stands on the PCB / lid)
    # acrylic stack
    panel_t: float
    panel_gap: float
    led: Led
    # plates
    pcb_t: float = 1.6
    mask_t: float = 2.0  # black acrylic light mask / bottom comb
    comb_t: float = 2.0  # black acrylic top comb
    pcb_d: float | None = None  # None -> computed
    base_kind: str = "printed cap"
    base_od: float | None = None
    base_h_above_rim: float = 6.0  # how far the base hides the bottom of the glass
    base_h_below: float = 12.0  # base height below Z=0 (socket, pins)
    tube_gap: float = 4.0  # gap between neighbouring bases on the meter
    clearance: float = 0.5  # radial clearance panel corner -> glass
    digit_aspect: float = 2.2  # height / width of a numeral
    digit_margin: float = 1.5  # panel edge -> numeral box
    digit_center_frac: float = 0.55  # 0 = just above base, 1 = just under top comb
    tab_into_pcb: float = 0.5  # how far the light tab dips into the LED cutout
    led_col_offset: int = 1  # panel i uses LED column (i + offset) % ncols: puts the
    # extreme front/back panels in the middle/right columns, freeing the front-left corner
    recommended: bool = False
    derived: dict = field(default_factory=dict)


VARIANTS = [
    Variant(
        id="slim",
        name="Slim · 25 mm tube",
        summary="Smallest meter. Thin 1 mm panels, tiny 2020 LEDs: needs factory (SMT) assembly.",
        container="Glass test tube 25 x 100 mm (round or flat bottom)",
        container_source="Shopee 平凡企劃社 圓底試管 (10–30 mm, 75–200 mm options) — confirm 25 mm option & length",
        glass_od=25.0,
        glass_wall=1.2,
        glass_len=100.0,
        glass_top="round",
        glass_end_t=1.2,
        glass_rim_z=1.6,
        panel_t=1.0,
        panel_gap=0.4,
        led=WS2812B_2020,
        mask_t=1.5,
        comb_t=1.5,
        tube_gap=3.0,
    ),
    Variant(
        id="nixie",
        name="Nixie · 30 mm tube",
        summary="IN-18-like proportions. 1 mm panels, hand-solderable reverse-mount LEDs. Recommended.",
        container="Glass test tube 30 x 100 mm (round bottom preferred, flat OK)",
        container_source="bottles.com.tw 試管 30*100mm 平底 NT$30 (C00297); round: Shopee 平凡企劃社 圓底試管",
        glass_od=30.0,
        glass_wall=1.3,
        glass_len=100.0,
        glass_top="round",
        glass_end_t=1.3,
        glass_rim_z=1.6,
        panel_t=1.0,
        panel_gap=0.5,
        led=SK6812MINI_E,
        pcb_d=31.0,
        base_h_below=4.8,  # printed tube cap sits in a 1 mm recess of the case lid (cad/case.py)
        recommended=True,
    ),
    Variant(
        id="jar",
        name="Jar · 47 mm glass jar",
        summary="Chunky. Your original 2 mm acrylic fits, bamboo lid becomes the base. Long meter (~46 cm).",
        container="Borosilicate jar 47 x 90 mm (120 ml) with bamboo screw lid, used upside-down",
        container_source="the 4.7 cm bamboo-lid jar listing (5–9 cm heights) — use the 9 cm / 120 ml one",
        glass_od=47.0,
        glass_wall=1.8,
        glass_len=80.0,
        glass_top="flat",
        glass_end_t=3.0,
        glass_rim_z=-2.0,
        panel_t=2.0,
        panel_gap=0.5,
        led=SK6812MINI_E,
        pcb_d=42.0,
        base_kind="bamboo lid (inverted)",
        base_od=49.0,
        base_h_above_rim=10.0,
        base_h_below=6.0,
        tube_gap=5.0,
    ),
]


def derive(v: Variant) -> dict:
    n = len(STACK_ORDER)
    led = v.led
    gid = v.glass_od - 2 * v.glass_wall
    r_in = gid / 2
    r_clear = r_in - v.clearance
    pitch = v.panel_t + v.panel_gap
    depth = (n - 1) * pitch + v.panel_t
    half_w_max = math.sqrt(max(r_clear**2 - (depth / 2) ** 2, 0))

    # --- LED columns -------------------------------------------------------
    ncols = math.ceil(led.keepout_y / pitch)
    # 0.5 mm between neighbouring columns' pads leaves room for the supply vias
    col_pitch = round(2 * led.pad_outer + 0.5, 1) if led.mount == "reverse" else round(led.body[0] + 0.4, 1)
    col_x = [round((c - (ncols - 1) / 2) * col_pitch, 3) for c in range(ncols)]
    tab_w = round(led.cutout[0] - 1.0, 2) if led.cutout else round(led.body[0] - 0.4, 2)

    panels = []
    for i, sym in enumerate(STACK_ORDER):
        y = round(-depth / 2 + v.panel_t / 2 + i * pitch, 3)
        c = (i + v.led_col_offset) % ncols
        panels.append({"index": i, "symbol": sym, "y": y, "led_col": c, "tab_x": col_x[c]})

    # --- widths ---------------------------------------------------------------
    max_tab = max(abs(x) for x in col_x) + tab_w / 2
    digit_w_max = 2 * half_w_max - 2 * v.digit_margin

    # --- heights ----------------------------------------------------------------
    z_pcb_top = v.pcb_t
    z_mask_top = z_pcb_top + v.mask_t
    z_glass_top = v.glass_rim_z + v.glass_len
    if v.glass_top == "round":
        z_inner_top = z_glass_top - v.glass_od / 2  # where the dome starts (inside ~ outside here)
    else:
        z_inner_top = z_glass_top - v.glass_end_t
    z_comb_top = z_inner_top - 1.0
    z_comb_bot = z_comb_top - v.comb_t
    z_base_top = v.glass_rim_z + v.base_h_above_rim
    lo, hi = z_base_top + 2.0, z_comb_bot - 2.0  # numeral must stay between base and comb
    avail_h = hi - lo
    digit_h = min(v.digit_aspect * digit_w_max, 0.85 * avail_h)
    digit_w = math.floor(min(digit_w_max, digit_h / v.digit_aspect) * 2) / 2
    digit_h = round(digit_w * v.digit_aspect, 1)
    panel_w = round(max(digit_w + 2 * v.digit_margin, 2 * max_tab + 1.0), 1)
    zc = lo + v.digit_center_frac * avail_h
    zc = min(max(zc, lo + digit_h / 2), hi - digit_h / 2)
    z_digit_bot = round(zc - digit_h / 2, 2)
    z_digit_top = round(zc + digit_h / 2, 2)
    z_tab_bot = z_pcb_top - v.tab_into_pcb if led.mount == "reverse" else z_pcb_top + 0.3
    top_tab_w = round(panel_w - 4.0, 1)

    # --- PCB, header, base ------------------------------------------------------
    led_r = 0.0
    for p in panels:
        hx = led.pad_outer
        hy = led.pad_dy + led.pad_w / 2
        led_r = max(led_r, math.hypot(abs(p["tab_x"]) + hx, abs(p["y"]) + hy))
    # 1x4 2.54 mm header: behind the LED block if it fits inside the glass bore,
    # otherwise beside it (pins running front-to-back).
    back_led_y = max(p["y"] for p in panels) + led.pad_dy + led.pad_w / 2
    header_y = round(back_led_y + 0.85 + 1.4, 1)
    header_r = math.hypot(3.81, header_y) + 0.85
    header_side = "back"
    if header_r > r_in - 0.2:
        side_x = round(max(abs(x) for x in col_x) + led.pad_outer + 0.85 + 1.4, 1)
        side_r = math.hypot(side_x, 3.81) + 0.85
        if side_r < header_r:
            header_side, header_y, header_r = "side", side_x, side_r
    pcb_d = v.pcb_d or round(max(v.glass_od + 1.0, 2 * (max(led_r, header_r) + 0.8)), 1)
    mask_d = round(min(gid - 0.4, pcb_d), 1)
    comb_d = round(gid - 0.4, 1)
    base_od = v.base_od or round(pcb_d + 4.0, 1)
    tube_pitch = round(base_od + v.tube_gap, 1)
    meter_len = round(7 * tube_pitch + base_od + 2 * 15, 0)

    checks = {
        "panel fits glass (corner radius <= r_clear)": math.hypot(panel_w / 2, depth / 2) <= r_clear + 1e-6,
        "tabs inside panel": max_tab <= panel_w / 2 - 0.3,
        "LED pads inside PCB": led_r <= pcb_d / 2 - 0.5,
        "header inside glass bore": header_r <= r_in - 0.2,
        "panel gap >= 0.3 mm (keeps TIR)": v.panel_gap >= 0.3,
        "numeral clear of base and top comb": lo - 1e-6 <= zc - digit_h / 2 and zc + digit_h / 2 <= hi + 1e-6,
    }

    return {
        "glass_id": round(gid, 2),
        "r_clear": round(r_clear, 2),
        "pitch": round(pitch, 3),
        "stack_depth": round(depth, 2),
        "panel_w_max": round(2 * half_w_max, 2),
        "panel_w": panel_w,
        "digit_w": digit_w,
        "digit_h": digit_h,
        "tab_w": tab_w,
        "top_tab_w": top_tab_w,
        "led_cols": ncols,
        "led_col_pitch": col_pitch,
        "led_col_x": col_x,
        "panels": panels,
        "z": {
            "pcb_top": z_pcb_top,
            "mask_top": round(z_mask_top, 2),
            "tab_bot": round(z_tab_bot, 2),
            "digit_bot": z_digit_bot,
            "digit_top": z_digit_top,
            "comb_bot": round(z_comb_bot, 2),
            "comb_top": round(z_comb_top, 2),
            "glass_rim": v.glass_rim_z,
            "glass_top": round(z_glass_top, 2),
            "inner_top": round(z_inner_top, 2),
            "base_top": round(z_base_top, 2),
            "base_bot": -v.base_h_below,
        },
        "pcb_d": pcb_d,
        "mask_d": mask_d,
        "comb_d": comb_d,
        "header_side": header_side,
        "header_y": header_y,  # Y of the row ("back") or X of the column ("side")
        "header_x": [-3.81, -1.27, 1.27, 3.81],
        "base_od": base_od,
        "tube_pitch": tube_pitch,
        "meter_len": meter_len,
        "tube_total_h": round(z_glass_top + v.base_h_below, 1),
        "checks": checks,
        "ok": all(checks.values()),
    }


def main() -> None:
    out = []
    for v in VARIANTS:
        d = derive(v)
        v.derived = d
        rec = asdict(v)
        rec["led"]["pad_outer"] = v.led.pad_outer
        out.append(rec)
        print(f"\n== {v.name}  ({'OK' if d['ok'] else 'CHECK FAILED'})")
        print(f"   glass {v.glass_od}x{v.glass_len} wall {v.glass_wall} -> ID {d['glass_id']}")
        print(
            f"   {len(STACK_ORDER)} panels {v.panel_t} mm @ {d['pitch']} pitch -> stack {d['stack_depth']} mm deep"
        )
        print(f"   panel {d['panel_w']} wide (max {d['panel_w_max']}), digit {d['digit_w']} x {d['digit_h']} mm")
        print(
            f"   LEDs {v.led.part}: {d['led_cols']} columns @ {d['led_col_pitch']} mm, PCB Ø{d['pcb_d']}, header y={d['header_y']}"
        )
        print(f"   base Ø{d['base_od']}, tube pitch {d['tube_pitch']}, meter ≈ {d['meter_len']} mm long")
        for k, ok in d["checks"].items():
            if not ok:
                print(f"   !! {k}")
    dst = ROOT / "build" / "variants.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps({"stack_order": STACK_ORDER, "variants": out}, indent=1, ensure_ascii=False))
    print(f"\nwrote {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
