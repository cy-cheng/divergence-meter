"""Single source of truth for divergence-meter tube geometry.

Every other generator (laser SVG/DXF, KiCad boards, printed case, diagrams, 3D viewer)
imports this module, so change numbers HERE and re-run `make`.  Run this file on its own
(`uv run cad/variants.py`) to print the sizes and fit checks; it needs only the standard
library, so KiCad's Python can import it too.

Coordinate system (all mm), shared by every generator:
    X  across the digit (panel width), + = right when looking at the meter
    Y  depth through the panel stack,  - = front (viewer side), + = back
    Z  height,                          0 = bottom face of the tube PCB

Panel 0 is the FRONT panel, panel N-1 the back one.
"""
from __future__ import annotations

import json
import math
import sys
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
    container: str  # what to buy
    container_source: str
    # --- the tube -----------------------------------------------------------------
    tube_material: str  # "acrylic" or "glass"
    tube_od: float
    tube_wall: float
    tube_len: float  # overall height of the tube including its top
    tube_top: str  # "plug": open tube + laser-cut top disc with the comb glued under it
    #                "round": closed hemispherical end (test tube); "flat": closed flat end (jar)
    tube_end_t: float  # thickness of the top (plug disc / flat end)
    tube_rim_z: float  # Z of the open rim (it stands on the tube PCB)
    wall_assumed: bool  # True until the real tube has been measured with calipers
    # --- acrylic stack ----------------------------------------------------------------
    panel_t: float
    panel_gap: float
    led: Led
    stack_bore: float | None = None  # size the panel stack for this bore instead of the real ID,
    #                                  so one PCB + panel set fits more than one tube
    clearance: float = 0.5  # radial clearance panel corner -> bore
    stack_play: float = 0.3  # vertical play under a plug top (absorbs the tube's cut-length error)
    comb_drop: float = 1.0  # round/flat tops: comb this far below the start of the closed end
    # --- plates, PCB, base --------------------------------------------------------------
    pcb_t: float = 1.6
    mask_t: float = 2.0  # black acrylic light mask (also locates the panel bottoms)
    comb_t: float = 2.0  # black acrylic top comb
    pcb_d: float | None = None  # None -> computed
    base_kind: str = "printed cap"
    base_od: float | None = None
    base_h_above_rim: float = 6.0  # how far the cap hides the bottom of the tube
    base_h_below: float = 12.0  # cap height below Z=0
    tube_gap: float = 4.0  # gap between neighbouring caps on the meter
    digit_aspect: float = 2.2  # height / width of a numeral
    digit_margin: float = 1.5  # panel edge -> numeral box
    digit_center_frac: float = 0.55  # 0 = just above the cap, 1 = just under the top comb
    tab_into_pcb: float = 0.5  # how far the light tab dips into the LED cutout
    led_col_offset: int = 1  # panel i uses LED column (i + offset) % ncols: keeps the
    #                          extreme front/back panels out of the left column (room for DIN)
    recommended: bool = False
    derived: dict = field(default_factory=dict)


# The panel stack is sized for the acrylic tube's 41 mm bore, so the same tube PCB, base
# board and panels also suit any container whose opening is at least that wide.
BORE = 41.0

VARIANTS = [
    Variant(
        id="acrylic",
        name="Acrylic tube · 45 mm",
        summary="The build to make. Clear acrylic tube with a laser-cut top, 2 mm panels, "
        "LEDs you can hand-solder or have factory-fitted. Every file in this repo is for it.",
        container="Clear extruded acrylic tube, OD 45 / ID 41 mm, cut to 80 mm",
        container_source="壓克力易購網 acrylicmall.com.tw 押出管 45×2 mm, NT$506 per 2 m (id 2322), cut on request",
        tube_material="acrylic",
        tube_od=45.0,
        tube_wall=2.0,
        tube_len=82.0,  # 80 mm of tube + the 2 mm top disc
        tube_top="plug",
        tube_end_t=2.0,
        tube_rim_z=1.6,
        wall_assumed=False,
        panel_t=2.0,
        panel_gap=0.5,
        led=SK6812MINI_E,
        stack_bore=BORE,
        clearance=0.8,  # extruded tube: the bore can be a few tenths under nominal
        pcb_d=44.6,  # a hair under the tube OD: board and tube share one straight cap bore
        base_od=50.0,
        base_h_above_rim=9.0,
        base_h_below=4.8,
        tube_gap=6.0,  # leaves a 5.7 mm web of lid between neighbouring caps (the case splits there)
        digit_aspect=2.0,
        recommended=True,
    ),
    Variant(
        id="jar",
        name="Glass jar · 47 mm",
        summary="Your bamboo-lid jar, upside-down, with the same PCBs and panels. Sizes only: "
        "measure the jar's mouth first (the stack needs a 41 mm opening) and adapt the lid by hand.",
        container="Borosilicate jar 47 x 90 mm (120 ml) with bamboo screw lid",
        container_source="the 4.7 cm bamboo-lid jar listing (5–9 cm heights): use the 9 cm / 120 ml one",
        tube_material="glass",
        tube_od=47.0,
        tube_wall=1.8,
        tube_len=80.0,
        tube_top="flat",
        tube_end_t=3.0,
        tube_rim_z=-2.0,
        wall_assumed=True,
        panel_t=2.0,
        panel_gap=0.5,
        led=SK6812MINI_E,
        stack_bore=BORE,
        clearance=0.8,
        comb_drop=3.0,  # the jar's closed end has a rounded corner
        pcb_d=44.6,
        base_kind="bamboo lid (inverted)",
        base_od=49.0,
        base_h_above_rim=10.0,
        base_h_below=6.0,
        tube_gap=7.0,  # same 56 mm spacing as the acrylic build, so the base board is shared
        digit_aspect=2.0,
    ),
]

# Derived fields that define the tube PCB and the socket spacing on the base board.
# Variants sharing those boards must agree on all of them.
PCB_KEYS = ("pitch", "panels", "led_col_x", "tab_w", "pcb_d", "header_side", "header_y", "tube_pitch")


def derive(v: Variant) -> dict:
    n = len(STACK_ORDER)
    led = v.led
    tube_id = v.tube_od - 2 * v.tube_wall
    r_in = tube_id / 2
    bore = v.stack_bore or tube_id
    r_clear = bore / 2 - v.clearance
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
    z_tube_top = v.tube_rim_z + v.tube_len
    if v.tube_top == "round":
        z_inner_top = z_tube_top - v.tube_od / 2  # where the dome starts (inside ~ outside here)
    else:
        z_inner_top = z_tube_top - v.tube_end_t
    plug = v.tube_top == "plug"
    # plug: the comb is glued under the top disc.  Otherwise it rests on the panel shoulders,
    # a little below the closed end.
    z_comb_top = z_inner_top if plug else z_inner_top - v.comb_drop
    z_comb_bot = z_comb_top - v.comb_t
    play = v.stack_play if plug else 0.0
    z_shoulder = z_comb_bot - play  # top of the panel body
    z_panel_top = z_comb_top - 0.2 - play  # tip of the top tab
    z_base_top = v.tube_rim_z + v.base_h_above_rim
    lo, hi = z_base_top + 2.0, z_shoulder - 2.0  # numeral must stay between cap and comb
    avail_h = hi - lo
    digit_h = min(v.digit_aspect * digit_w_max, 0.85 * avail_h)
    digit_w = math.floor(min(digit_w_max, digit_h / v.digit_aspect) * 2) / 2
    digit_h = round(digit_w * v.digit_aspect, 1)
    panel_w = round(max(digit_w + 2 * v.digit_margin, 2 * max_tab + 0.8), 1)
    zc = lo + v.digit_center_frac * avail_h
    zc = min(max(zc, lo + digit_h / 2), hi - digit_h / 2)
    z_digit_bot = round(zc - digit_h / 2, 2)
    z_digit_top = round(zc + digit_h / 2, 2)
    z_tab_bot = z_pcb_top - v.tab_into_pcb if led.mount == "reverse" else z_pcb_top + 0.3

    # --- PCB, header, base ------------------------------------------------------
    led_r = 0.0
    for p in panels:
        hx = led.pad_outer
        hy = led.pad_dy + led.pad_w / 2
        led_r = max(led_r, math.hypot(abs(p["tab_x"]) + hx, abs(p["y"]) + hy))
    # 1x4 2.54 mm header: behind the LED block if it fits inside the tube bore,
    # otherwise beside it (pins running front-to-back).
    back_led_y = max(p["y"] for p in panels) + led.pad_dy + led.pad_w / 2
    header_y = round(back_led_y + 0.85 + 1.4, 1)
    header_r = math.hypot(3.81, header_y) + 0.85
    header_side = "back"
    if header_r > bore / 2 - 0.2:
        side_x = round(max(abs(x) for x in col_x) + led.pad_outer + 0.85 + 1.4, 1)
        side_r = math.hypot(side_x, 3.81) + 0.85
        if side_r < header_r:
            header_side, header_y, header_r = "side", side_x, side_r
    pcb_d = v.pcb_d or round(max(v.tube_od + 1.0, 2 * (max(led_r, header_r) + 0.8)), 1)
    mask_d = round(min(tube_id - 0.4, pcb_d), 1)
    comb_d = round(tube_id - 0.4, 1)
    base_od = v.base_od or round(pcb_d + 4.0, 1)
    tube_pitch = round(base_od + v.tube_gap, 1)
    meter_len = round(7 * tube_pitch + base_od + 2 * 15, 0)

    checks = {
        "panel fits the bore (corner radius <= bore/2 - clearance)":
            math.hypot(panel_w / 2, depth / 2) <= r_clear + 1e-6,
        "tabs inside panel": max_tab <= panel_w / 2 - 0.3,
        "LED pads inside PCB (>= 0.4 mm to the edge)": led_r <= pcb_d / 2 - 0.4,
        "header inside the bore": header_r <= bore / 2 - 0.2,
        "panel gap >= 0.3 mm (keeps total internal reflection)": v.panel_gap >= 0.3,
        "numeral clear of cap and top comb": lo - 1e-6 <= zc - digit_h / 2 and zc + digit_h / 2 <= hi + 1e-6,
    }

    return {
        "tube_id": round(tube_id, 2),
        "stack_bore": bore,
        "r_clear": round(r_clear, 2),
        "pitch": round(pitch, 3),
        "stack_depth": round(depth, 2),
        "panel_w_max": round(2 * half_w_max, 2),
        "panel_w": panel_w,
        "panel_h": round(z_panel_top - z_tab_bot, 2),
        "digit_w": digit_w,
        "digit_h": digit_h,
        "tab_w": tab_w,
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
            "shoulder": round(z_shoulder, 2),
            "panel_top": round(z_panel_top, 2),
            "comb_bot": round(z_comb_bot, 2),
            "comb_top": round(z_comb_top, 2),
            "tube_rim": v.tube_rim_z,
            "tube_top": round(z_tube_top, 2),
            "inner_top": round(z_inner_top, 2),
            "base_top": round(z_base_top, 2),
            "base_bot": -v.base_h_below,
        },
        "tube_cut_len": round(v.tube_len - v.tube_end_t, 1) if plug else None,
        "top_disc_d": v.tube_od if plug else None,
        "pcb_d": pcb_d,
        "mask_d": mask_d,
        "comb_d": comb_d,
        "header_side": header_side,
        "header_y": header_y,  # Y of the row ("back") or X of the column ("side")
        "header_x": [-3.81, -1.27, 1.27, 3.81],
        "base_od": base_od,
        "tube_pitch": tube_pitch,
        "meter_len": meter_len,
        "tube_total_h": round(z_tube_top + v.base_h_below, 1),
        "checks": checks,
        "ok": all(checks.values()),
    }


def load() -> dict:
    """All variants with their derived geometry, as plain dicts."""
    out = []
    for v in VARIANTS:
        v.derived = derive(v)
        rec = asdict(v)
        rec["led"]["pad_outer"] = v.led.pad_outer
        out.append(rec)
    return {"stack_order": STACK_ORDER, "variants": out}


def get(variant_id: str | None = None) -> dict:
    """One variant by id; the recommended one when no id is given."""
    for v in load()["variants"]:
        if v["id"] == variant_id or (variant_id is None and v["recommended"]):
            return v
    raise SystemExit(f"unknown variant {variant_id!r}; have {[v.id for v in VARIANTS]}")


def boards_shared(data: dict | None = None) -> bool:
    ds = [v["derived"] for v in (data or load())["variants"]]
    return all(d[k] == ds[0][k] for d in ds for k in PCB_KEYS)


def main() -> None:
    data = load()
    for v in data["variants"]:
        d = v["derived"]
        print(f"\n== {v['name']}  ({'OK' if d['ok'] else 'CHECK FAILED'})")
        print(f"   tube {v['tube_od']}x{v['tube_len']} wall {v['tube_wall']} -> ID {d['tube_id']}"
              f" (stack sized for a {d['stack_bore']} bore)")
        print(f"   {len(STACK_ORDER)} panels {v['panel_t']} mm @ {d['pitch']} pitch -> stack {d['stack_depth']} mm deep")
        print(f"   panel {d['panel_w']} x {d['panel_h']} (max width {d['panel_w_max']}), "
              f"digit {d['digit_w']} x {d['digit_h']} mm")
        print(f"   LEDs {v['led']['part']}: {d['led_cols']} columns @ {d['led_col_pitch']} mm, "
              f"PCB Ø{d['pcb_d']}, header y={d['header_y']}")
        print(f"   cap Ø{d['base_od']}, tube pitch {d['tube_pitch']}, meter ≈ {d['meter_len']} mm long")
        for k, ok in d["checks"].items():
            if not ok:
                print(f"   !! {k}")
    same = boards_shared(data)
    print(f"\nall variants share the tube PCB and base board: {'yes' if same else 'NO - they differ'}")
    if not (same and all(v["derived"]["ok"] for v in data["variants"])):
        raise SystemExit(1)
    if "--json" in sys.argv:
        dst = ROOT / "build" / "variants.json"
        dst.parent.mkdir(exist_ok=True)
        dst.write_text(json.dumps(data, indent=1, ensure_ascii=False))
        print(f"wrote {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
