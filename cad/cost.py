"""Cost estimate for 1 or 10 meters -> docs/cost.md

    uv run cad/cost.py

Every price below is an ESTIMATE in one place, so correct a number here and re-run.
Laser time and 3D printing are counted as free; sheet and tube material are not.
"What is known" is marked [quoted]; the rest is my estimate from typical prices and
has not been checked against a live quote.
"""
from __future__ import annotations

import math
from pathlib import Path

import variants

ROOT = Path(__file__).resolve().parent.parent
RATE = 32.0  # NT$ per US$
LEDS_PER_TUBE, TUBES = 11, 8

# --- JLCPCB (US$) -----------------------------------------------------------------------------
# Boards over 100 mm, and panels of several boards, are priced by area (not the US$2 offer).
PANEL_USD = {5: 10, 25: 34}  # tube_panel (4 boards), "panel by customer", by quantity
SINGLE_USD = {10: 5, 100: 18}  # single tube boards at the small-board offer price
BASE_USD = {5: 15, 10: 28}  # base board, 448 x 50 mm
SHIP_USD = {1: 12, 10: 22}  # to Taiwan, by number of meters in the box
ASSEMBLY_FIXED_USD = 8.18 + 1.53 + 3.07 + 0.45  # [quoted] Economic PCBA: setup, stencil, one extended part, check
JOINT_USD = 0.0016  # [quoted] per solder joint
LED_USD_ASSEMBLED, CAP_USD = 0.07, 0.012
# --- LCSC, if you solder the LEDs yourself (US$) ----------------------------------------------
LED_USD = {100: 0.073, 1000: 0.06}  # [quoted] 50+ tier is about 0.07; the 1000 tier is my estimate
LCSC_SHIP_USD = {100: 9, 1000: 12}
# --- bought in Taiwan (NT$) ---------------------------------------------------------------------
TUBE_STICK = 506  # [quoted] 壓克力易購網, extruded 45 x 2 mm, 2 m, tax included
PIECES_PER_STICK = 22  # 80 mm pieces from 2 m, allowing 4 mm per cut and trimmed ends
CUT_FEE, TUBE_SHIP = 5, {1: 180, 10: 250}  # per cut and per order: both guesses, the shop quotes them
CLEAR_PER_M2, BLACK_PER_M2 = 800, 900  # 2 mm cast acrylic sheet
ESP32, SMALL_PARTS, SOCKETS_HEADERS, SCREWS_FEET, TUBE_CAPS_0805 = 100, 20, 43, 34, 16
IMPORT_FREE_UNDER, VAT = 2000, 0.05  # Taiwan: parcels above NT$2,000 pay 5 % tax


def vat(nt: float) -> float:
    return nt * VAT if nt > IMPORT_FREE_UNDER else 0.0


def scenario(n: int, factory: bool) -> dict:
    """Line items in NT$ for n meters. factory = JLCPCB solders the LEDs and capacitors."""
    v = variants.get()
    boards = TUBES * n
    rows: list[tuple[str, float, str]] = []
    if factory:
        panels = 5 if n == 1 else 25
        assembled = 3 if n == 1 else 25  # panels they populate (4 boards each)
        b = assembled * 4
        joints = b * (LEDS_PER_TUBE * 4 + 2 * 2)
        assembly = ASSEMBLY_FIXED_USD + joints * JOINT_USD + b * LEDS_PER_TUBE * LED_USD_ASSEMBLED + b * 2 * CAP_USD
        rows.append((f"Tube boards: {panels} panels of 4", PANEL_USD[panels] * RATE, f"{panels * 4} boards, need {boards}"))
        rows.append((f"LEDs + capacitors fitted on {b} of them", assembly * RATE,
                     f"{b * LEDS_PER_TUBE} LEDs, {joints:,} solder joints done for you"))
        jlc = PANEL_USD[panels] + assembly
    else:
        singles = 10 if n == 1 else 100
        leds = 100 if n == 1 else 1000
        rows.append((f"Tube boards: {singles} single boards", SINGLE_USD[singles] * RATE, f"need {boards}"))
        lcsc = (leds * LED_USD[leds] + LCSC_SHIP_USD[leds]) * RATE
        rows.append((f"{leds} LEDs from LCSC, with their shipping", lcsc + vat(lcsc),
                     f"you solder {boards * LEDS_PER_TUBE * 4:,} joints"))
        rows.append(("0805 capacitors for the tube boards", TUBE_CAPS_0805 * n, ""))
        jlc = SINGLE_USD[singles]
    base_qty = 5 if n == 1 else 10
    rows.append((f"Base board: {base_qty} pcs", BASE_USD[base_qty] * RATE, f"448 × 50 mm, need {n}"))
    jlc_total = (jlc + BASE_USD[base_qty] + SHIP_USD[n]) * RATE
    rows.append(("JLCPCB shipping to Taiwan", SHIP_USD[n] * RATE, ""))
    if vat(jlc_total):
        rows.append(("Import tax on that parcel (5 %)", vat(jlc_total), "parcels above NT$2,000"))
    sticks = math.ceil(boards * 1.1 / PIECES_PER_STICK)
    pieces = sticks * PIECES_PER_STICK
    rows.append((f"Acrylic tube: {sticks} × 2 m, cut into {pieces} pieces",
                 sticks * TUBE_STICK + pieces * CUT_FEE + TUBE_SHIP[n], f"need {boards}; cutting fee and delivery are guesses"))
    d = v["derived"]
    clear_m2 = 2 * 0.409 * 0.358 * n  # two 4-tube sheets per meter
    rows.append(("Clear 2 mm acrylic sheet (panels, tops)", clear_m2 * CLEAR_PER_M2, f"{clear_m2:.2f} m²"))
    rows.append(("Black 2 mm acrylic sheet (masks, combs)", 0.175 * 0.187 * n * BLACK_PER_M2, ""))
    rows.append((f"ESP32-C3 SuperMini × {n}", ESP32 * n, ""))
    rows.append(("Level shifter, resistor, capacitors, button", SMALL_PARTS * n, ""))
    rows.append(("Sockets and pin headers", SOCKETS_HEADERS * n, f"{8 * n} of each"))
    rows.append(("M3 × 20 screws, rubber feet", SCREWS_FEET * n, f"{12 * n} screws"))
    total = sum(r[1] for r in rows)
    return {"n": n, "factory": factory, "rows": rows, "total": total, "each": total / n,
            "tube": f"{v['tube_od']:g} × {d['tube_cut_len']:g} mm"}


def summary() -> dict:
    s = {(n, f): scenario(n, f) for n in (1, 10) for f in (False, True)}
    return {"one_hand": round(s[1, False]["total"], -2), "one_factory": round(s[1, True]["total"], -2),
            "ten_hand_each": round(s[10, False]["each"], -1), "ten_factory_each": round(s[10, True]["each"], -1),
            "ten_factory_total": round(s[10, True]["total"], -2), "rate": RATE}


def table(a: dict, b: dict) -> str:
    """Two scenarios side by side when their rows differ, as two short tables."""
    out = []
    for sc in (a, b):
        who = "JLCPCB solders the LEDs" if sc["factory"] else "You solder the LEDs"
        out.append(f"**{who}**\n")
        out.append("| Item | NT$ | Note |\n|---|---:|---|")
        for label, nt, note in sc["rows"]:
            out.append(f"| {label} | {nt:,.0f} | {note} |")
        each = f" = NT${sc['each']:,.0f} per meter" if sc["n"] > 1 else ""
        out.append(f"| **Total** | **{sc['total']:,.0f}** | US${sc['total'] / RATE:,.0f}{each} |\n")
    return "\n".join(out)


def main() -> None:
    s = summary()
    md = f"""# Cost

<!-- GENERATED by cad/cost.py: edit the prices there, then run `make docs`. -->

These are estimates, in NT$ at {RATE:g} per US$. Laser time and 3D printing are counted as
free. Tube and sheet material are included.

| | You solder the LEDs | JLCPCB solders the LEDs |
|---|---:|---:|
| One meter | NT${s['one_hand']:,.0f} | NT${s['one_factory']:,.0f} |
| Ten meters, each | NT${s['ten_hand_each']:,.0f} | NT${s['ten_factory_each']:,.0f} |

## Why one meter costs so much more than a tenth of ten

The boards are cheap; the minimum orders are not. For a single meter you still buy 5 base
boards (you need 1), 10 or 20 tube boards (you need 8), a 2 m stick of tube (you need
0.7 m) and pay one parcel's shipping. Ten meters use nearly everything they pay for.

The base board and the tube panels are also priced by area. JLCPCB's US$2 offer covers only
a single board of 100 × 100 mm or less: the base board is 448 mm long, and a panel of several
boards joined by tabs counts as a normal order.

## One meter

{table(scenario(1, False), scenario(1, True))}
## Ten meters

{table(scenario(10, False), scenario(10, True))}
At ten meters, factory soldering costs about NT${s['ten_factory_each'] - s['ten_hand_each']:,.0f} more per
meter and saves 3,520 hand solder joints, so it is the sensible choice. You still solder the
4-pin header on each tube board and the parts on the base board.

## How firm these numbers are

- **Quoted by the seller:** the acrylic tube (NT$506 per 2 m), JLCPCB's assembly fees, the
  LED's price at small quantities.
- **Estimated:** JLCPCB's price for the long base board and for the tube panels (their site
  quotes these only in the order form), shipping, the tube cutting fee and delivery, sheet
  prices, the ESP32 and small parts. Expect the totals to be within about 25 %.
- **Not included:** a USB-C charger and cable, filament, solder, and the optional DS3231
  clock module (about NT$60).
"""
    dst = ROOT / "docs" / "cost.md"
    dst.write_text(md)
    print(f"wrote {dst.relative_to(ROOT)}: one meter NT${s['one_hand']:,.0f} / {s['one_factory']:,.0f}, "
          f"ten meters NT${s['ten_hand_each']:,.0f} / {s['ten_factory_each']:,.0f} each")


if __name__ == "__main__":
    main()
