# Divergence Meter: edge-lit acrylic tubes

An 8-tube divergence meter (`1.048596`) built from glass tubes, laser-cut acrylic and
addressable LEDs, in the spirit of Theo Long's 2017 "LED Nixie Tube Divergence Meter"
(<https://youtu.be/wd1KjcEkepc>; the original repo is gone).

Everything is **parametric**. One file, `cad/variants.py`, holds the numbers. The laser
files, the KiCad board, the firmware LED map and the 3D viewer are all generated from it,
so they can't drift apart.

| | |
|---|---|
| ![tube PCB, top](docs/img/pcb_tube_top.png) | ![laser panels](docs/img/laser_nixie_panels.png) |
| Tube PCB Ø31, top side: the 11 cutouts are where each panel's light tab drops onto its LED | One tube's 11 panels, 1 mm clear acrylic: red = cut, blue = engrave |

**3D prototype:** open `viewer/index.html` in a browser. You can switch tube sizes, type a
worldline, roll it, explode the tube, X-ray the base, and read the sizes and a section drawing.

---

## 1. How it works

```
             ╭───╮  glass tube, upside down (Ø30 × 100, round end up)
             │   │
             │ ┌─┴─┐ top comb, 2 mm black acrylic: holds panel tops
             │ │|||│
             │ │|||│ 11 panels, 1 mm clear acrylic, 0.5 mm air gaps
             │ │|||│ each panel = one engraved numeral (0-9) or the decimal point
             │ │|||│
             │ └┬┬┬┘ light tabs pass through...
        ┌────┴──┴┴┴──┐ black mask plate, 2 mm: one slot per tab, blocks stray light
        │  ══════════│ tube PCB Ø31: 11 LEDs underneath, shining up through cutouts
        │  ▔ ▔ ▔ ▔   │
        └──┬──┬──┬──┬┘ base cap; 4 pins: DI  5V  G  DO
```

* **Optics:** each panel has its own LED. The LED's light enters the panel's bottom edge
  and travels up by total internal reflection. It escapes only where the laser
  scratched the surface, so only that panel's numeral glows. Lighting LED *k* shows
  symbol *k*.
* **Crosstalk:** LEDs can't sit 1.5 mm apart (that's the panel pitch), so the light tabs
  are **staggered into 3 columns**: panel *i* uses column `(i+1) % 3`. The PCB cutouts and the black
  mask plate let each LED reach only its own tab.
* **Electronics:** all 88 LEDs (8 × 11) form one WS2812-protocol chain. Each tube board has
  4 pins (DI, 5V, G, DO); the base wires DO of tube *n* to DI of tube *n+1*. A single
  ESP32-C3 drives the chain through a 74AHCT1G125 level shifter, and keeps time over Wi-Fi/NTP.
* **Look:** an optional perforated "anode mesh" sleeve inside the glass, as in the
  reference video, makes it read as a nixie.

**Wiring diagrams** (`uv run cad/pictorial.py`, `uv run cad/wiring.py`; also the "Base wiring" and
"Tube circuit" views in the viewer). Parts are drawn at real size with their pins where they really are:

* `docs/img/wiring_base.png`: the base: ESP32-C3 SuperMini, 74AHCT1G125 level shifter, 330 Ω, the
  8 tube sockets, the bulk capacitor and an optional DS3231. A base PCB will make these connections.
* `docs/img/assembly_tube.png`: one tube board seen from the side you solder, with each LED's panel
  symbol and its position in the data chain.
* `docs/img/schematic_tube.png`: the same tube board as a logical schematic.

![base wiring](docs/img/wiring_base.png)
![tube board assembly](docs/img/assembly_tube.png)

## 2. Three sizes

All three pass the fit checks in `cad/variants.py`. **Nixie is the recommended build.**

| | Slim | **Nixie** | Jar |
|---|---|---|---|
| Container | test tube Ø25 × 100 | **test tube Ø30 × 100** | glass jar Ø47 × 90 (bamboo lid = base) |
| Glass ID (wall assumed) | 22.6 (1.2) | **27.4 (1.3)** | 43.4 (1.8) |
| Acrylic | 1 mm, 0.4 gap | **1 mm, 0.5 gap** | 2 mm, 0.5 gap |
| Stack depth (11 panels) | 15.0 | **16.0** | 27.0 |
| Panel W × H | 15.5 × 86 | **20.5 × 84.3** | 26 × 72.7 |
| Numeral W × H | 12.5 × 27.5 | **17.5 × 38.5** | 23 × 50.6 |
| LED | WS2812B-2020 (needs SMT) | **SK6812MINI-E (hand solder)** | SK6812MINI-E |
| LED columns | 2 | **3 @ 8.0** | 2 |
| Tube PCB | Ø26 | **Ø31** (generated, DRC-clean) | Ø42 |
| Base Ø / tube pitch | 30 / 33 | **35 / 39** | 49 / 54 |
| Meter length (approx.) | 291 | **338** | 457 |

All dimensions in mm.

Why not 2 mm acrylic in the 30 mm tube? 11 × 2 mm plus gaps makes a 27 mm-deep stack, and
a 27 mm bore leaves no width for the front and back panels. 2 mm works only in the jar.

**Containers you suggested:** the 47 mm bamboo-lid jar is usable (the *Jar* variant; use the
9 cm / 120 ml size). It's squat (about 1.9:1 instead of a nixie's ~3:1) and makes a 46 cm meter.
I'd skip the PET pill bottles: their 24–35 mm mouths limit the insert to the same digit
size as the 30 mm tube, it sits inside a fatter shouldered bottle, PET is hazier than glass,
and the sellers warn about scratches.

**Where to buy the tube (Taiwan):**
* bottles.com.tw 青山儀器 "試管 30*100mm 平底", NT$30, in stock (flat bottom, works upside down).
* Round end (more nixie-like): Shopee 平凡企劃社 "高硼矽玻璃試管 圓底試管附木塞" lists 10–30 mm
  diameters and 75–200 mm lengths. Confirm the 30 × 100 option with the seller before ordering.
* **Measure** the real inner diameter, wall and length with calipers, put them in
  `cad/variants.py`, and regenerate everything. The wall thickness is the only guessed number.

### Nixie tube, heights (z = 0 at the bottom of the tube PCB)

| z (mm) | |
|---|---|
| 101.6 | top of the glass (round end starts at 86.6) |
| 83.6 – 85.6 | top comb |
| 30.0 – 68.5 | numeral (17.5 × 38.5) |
| 7.6 | top of the base cap (hides the PCB and mask) |
| 3.6 | panels stand on the mask plate (1.6 – 3.6) |
| 1.1 | tip of each light tab, 0.5 mm into the LED cutout |
| 0 – 1.6 | tube PCB; LEDs hang below it |
| −12 | bottom of the base cap (socket) |

## 3. Repository

```
cad/variants.py        sizes for all variants + fit checks  -> build/variants.json
cad/glyphs.py          single-stroke nixie-style numerals (original design)
cad/laser.py           laser files -> laser/<variant>/
laser/<v>/panels_1tube.svg|dxf        one tube's 11 panels (test cut)
laser/<v>/panels_set8.svg|dxf         all 88 panels (≈505 × 376 mm for nixie)
laser/<v>/*_fill.svg                  same, numerals as filled 0.7 mm strokes (raster)
laser/<v>/plates_set8.svg|dxf         8 masks + 8 combs (black acrylic)
pcb/gen_tube_board.py  KiCad 10 board: placement, nets, hand-written routing, panel
pcb/nixie/tube.kicad_pcb              single tube board (open in KiCad)
pcb/nixie/panel3x3.kicad_pcb          9 boards, 97 × 97 mm, mouse bites
pcb/nixie/fab/*-gerbers.zip           upload to JLCPCB
pcb/gen_base_board.py  KiCad base board the 8 tubes plug into (ESP32, shifter, sockets, button)
pcb/nixie/base.kicad_pcb              base board, 340 × 44 mm, DRC-clean
cad/case.py            3D-printable case -> case/stl/ (tray + lid in halves, tube cap ×8)
pcb/divergence.pretty/                project footprints (MINI-E reverse mount, 0805, header)
pcb/export_fab.sh                     regenerate gerbers + drill
firmware/divergence_meter/            ESP32-C3 + FastLED draft; tube_map.h is generated
cad/pictorial.py       real-size wiring pictures -> docs/img/wiring_base.*, assembly_tube.*
cad/wiring.py          tube board schematic -> docs/img/schematic_tube.*
viewer/template.html, build_viewer.py 3D prototype + diagrams -> viewer/index.html
```

Regenerate everything after changing a number:

```sh
uv run cad/variants.py          # sizes + checks
uv run cad/laser.py             # SVG/DXF
python3 pcb/gen_tube_board.py --variant nixie   # system python: needs KiCad's pcbnew
python3 pcb/gen_base_board.py --variant nixie
./pcb/export_fab.sh nixie
uv run cad/case.py              # STL
uv run cad/pictorial.py && uv run cad/wiring.py
uv run viewer/build_viewer.py
```

KiCad's footprint and symbol libraries aren't installed on this machine. The board only
uses the project's own `pcb/divergence.pretty`, but to edit comfortably in KiCad run
`sudo pacman -S kicad-library kicad-library-3d`.

## 4. Making one

**Laser (test 1 tube first):** `laser/nixie/panels_1tube.svg` on **1 mm clear cast
acrylic**. Cast acrylic engraves white and frosty; extruded engraves clearer and glows
less. Blue lines: vector/line engrave at low power and high speed (a 0.2–0.3 mm scratch is
enough). If the glow is too thin, use `*_fill.svg` (raster). Red: cut. Keep the protective
film on while cutting, and write the panel number on the film. The engraved face points
to the front. Plates come from **2 mm black acrylic**. Panels are ordered front to back:
`. 1 7 4 2 3 5 9 6 0 8`.

**Optical test without the PCB:** stand the stack on the mask plate over a WS2812 strip
(or one LED under each tab) before the boards arrive. This checks brightness, crosstalk
and the engraving settings.

**PCB (JLCPCB):** upload `pcb/nixie/fab/panel3x3-gerbers.zip` with 2 layers, 1.6 mm,
**black solder mask** (absorbs stray light), "panel by customer" and quantity 5. That gives
45 tube boards (5 meters' worth) for the price of a 100 × 100 board. Snap the boards apart at
the mouse bites and file the nubs.

**Assembly:** each SK6812MINI-E goes on the **bottom** side with its lens pointing up
through the cutout. The package's chamfered corner marks pin 3 (GND); match it to the
chamfer on the board's B.Fab layer, then solder the 4 gull-wing leads with an iron. The 1×4 header goes in from the bottom, plastic body below
and pins pointing down into the socket. Pin 1 (square) is DI.

**Base:** each tube plugs into a 4-pin socket. Wire 5 V and GND to every socket and DO→DI
from socket to socket. The case can be laser-cut or 3D-printed; that's still to design.

### Base board and printed case

| | |
|---|---|
| ![case](docs/img/case_assembled.png) | ![tube cap](docs/img/case_cap.png) |
| Printed case: tray + lid, each split in two halves (~173 × 51 mm, any printer) | Tube cap (print 8): PCB ledge, pockets for the parts, keyed socket slot |

* **Base board** (`pcb/nixie/base.kicad_pcb`, gerbers in `pcb/nixie/fab/base-gerbers.zip`), 340 × 44 mm:
  the 8 sockets on top (39 mm apart), with the ESP32-C3 SuperMini soldered **underneath, parts side
  down**, its USB-C at the left edge. Trim the module's pins flush on the top side. Also on the board:
  74AHCT1G125 + 330 Ω + 100 nF, a 1000 µF cap (underneath), a 6×6 × 9.5 mm tactile switch
  (the mode button, poking through the lid) and a header for an optional DS3231. Copper fills
  carry 5 V and GND, so there are no wires.
* **Before ordering:** check the SuperMini's row spacing with calipers. The footprint assumes
  15.24 mm, the breadboard standard.
* **Case** (`case/stl/`): `tray_left/right`, `lid_left/right` (already flipped top-face-down
  for printing) and `tube_cap` ×8. 8 × M3 × 20 countersunk screws go lid → base board → tray
  standoffs, so the board holds the two halves together. Each tube plugs straight into its
  socket, which rises through the lid into the cap. The glass sits in the cap's bore on top of
  the tube PCB; fix it with a few dabs of clear silicone.

## 5. Parts for one meter (nixie)

| Part | Qty | Notes |
|---|---|---|
| Glass tube 30 × 100 | 8 (+2) | see above |
| 1 mm clear cast acrylic | ~510 × 380 mm | all 88 panels |
| 2 mm black acrylic | ~240 × 75 mm | masks + combs |
| SK6812MINI-E | 88 (+12) | LCSC C5149201; Shopee "SK6812 MINI-E" |
| Tube PCB panel | 1 order | JLCPCB, 5 panels = 45 boards |
| 0805 10 µF + 100 nF | 8 + 8 | hand-solder footprints |
| 1×4 pin header + female socket | 8 + 8 | |
| Base board | 1 order | JLCPCB, 5 pcs |
| 6×6 tactile switch, 9.5 mm tall | 1 | mode button |
| M3 × 20 countersunk screws | 8 | lid → base board → tray |
| ESP32-C3 SuperMini | 1 | |
| 74AHCT1G125 (SOT-23-5) + 100 nF | 1 + 1 | 3.3 V → 5 V data |
| 330 Ω 0805, 1000 µF / 10 V | 1 + 1 | data series R, bulk cap |
| USB-C charger (into the ESP32's port) | 1 | powers everything; firmware caps the LEDs at 1.5 A |
| DS3231 RTC (optional) | 1 | clock without Wi-Fi |

Typical draw is under 0.3 A: one panel lit per tube, orange. All 88 LEDs at full white
would draw about 3.2 A.

## 6. Cost

Laser cutting and 3D printing are counted as free. These are averages; check the live JLCPCB / LCSC quotes.

| | You solder the LEDs | JLCPCB solders the LEDs |
|---|---|---|
| Tube boards (5 panels = 45 boards) | NT$130 | NT$130 |
| Base board (5 pcs) | NT$480 | NT$480 |
| JLCPCB shipping to Taiwan (one box) | NT$385 | NT$385 |
| 100 × SK6812MINI-E + LCSC shipping | NT$510 | included in assembly |
| JLCPCB assembly of 2 panels (18 boards) incl. LEDs, + panel rails | | NT$1,025 |
| ESP32-C3 SuperMini | NT$130 | NT$130 |
| Shifter, resistor, capacitors, switch | NT$65 | NT$65 |
| Sockets, headers, M3 screws, feet | NT$120 | NT$120 |
| 10 glass tubes + shipping | NT$365 | NT$365 |
| **Total** | **≈ NT$2,200 (US$68)** | **≈ NT$2,700 (US$84)** |

Acrylic sheet isn't included; add about NT$400 if your makerspace doesn't supply it. The order
leaves boards for 4 more meters, which cost about NT$1,000 each (LEDs, tubes, ESP32, small parts).

## 7. Status and next steps

- [x] Sizes for 3 variants, with fit checks
- [x] Laser files (panels, masks, combs) for all 3
- [x] Nixie tube PCB: placed, routed, DRC 0 violations / 0 unconnected; 3×3 panel + gerbers
- [x] Base board: placed, routed, DRC 0 / 0; gerbers
- [x] 3D-printable case (tray + lid halves, tube caps)
- [x] 3D viewer, real-size wiring pictures
- [x] Firmware draft (not yet compiled or flashed)
- [ ] Buy 2–3 tubes; measure ID, wall and length; update `cad/variants.py`
- [ ] Laser-cut one tube; tune engrave power; check the glow and crosstalk on an LED strip
- [ ] Review the PCB in KiCad (LED orientation against the datasheet, fab drawing), then order
- [ ] Measure an ESP32-C3 SuperMini (row spacing) before ordering the base board
- [ ] Test-print one tube cap and one lid half; check the socket height and tube fit
- [ ] PCBs for Slim (2020 SMT) and Jar (2 columns): the generator currently routes the 3-column layout
- [ ] Firmware: build, flash, web page for colour and modes

## 8. Reference

Theo Long's video (2017, 4 min) shows the same architecture. Each tube is a round-top glass
tube (~30 × 85 mm) with a dark perforated mesh sleeve, numerals glowing orange behind it,
and a machined aluminium base cap holding a small PCB with **4 pins**. The tubes are
daisy-chained and plug into an acrylic + 3D-printed base, run by one Arduino from a 5 V power
bank. The LEDs are RGB ("you don't have to stick with orange"). The decimal-point tube lights
a single dot at the lower right.
