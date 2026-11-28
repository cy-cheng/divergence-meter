# Divergence Meter

An 8-tube divergence meter (`1.048596`) made from clear acrylic tubes, laser-cut acrylic
panels and addressable LEDs. It follows the idea of Theo Long's 2017 "LED Nixie Tube
Divergence Meter" (<https://youtu.be/wd1KjcEkepc>), whose files are no longer online.

![The eight tube boards, the controller parts and how they connect](docs/img/wiring_base.png)

Everything here is generated from one file of numbers, `cad/variants.py`: the laser
sheets, both circuit boards, the printed case, the wiring pictures and the 3D viewer.
Change a number, run `make`, and all of them follow.

**Nothing has been built yet.** The boards pass KiCad's design check and the parts fit
each other on paper. See [what is not verified](#what-is-not-verified) before ordering.

## How it works

- Each tube holds 11 panels of 2 mm clear acrylic, one per symbol (0–9 and the decimal
  point), standing 0.5 mm apart.
- Each panel has its own LED underneath. The light travels up inside the panel and shows
  only where the laser scratched the numeral, so lighting one LED shows one numeral.
- The LEDs sit under a small round board and shine up through cutouts. A black acrylic
  plate on top of the board keeps each LED's light in its own panel.
- All 88 LEDs form one data chain. Each tube has 4 pins (data in, 5 V, ground, data out)
  and plugs into a socket on a long base board, which carries the ESP32 and the power.
- A printed case holds the base board. One USB-C cable powers everything.

## What you make

| Part | File | Made from | Per meter |
|---|---|---|---:|
| Numeral panels, tube tops | `fab/laser/clear-2mm_*` | 2 mm clear cast acrylic | 88 + 8 |
| Light masks, combs | `fab/laser/black-2mm_*` | 2 mm black acrylic | 8 + 8 |
| Tubes | [buy](docs/sourcing.md) | acrylic tube 45 × 2 mm, cut to 80 mm | 8 |
| Tube board | `fab/pcb/tube_panel-gerbers.zip` | PCB, 4 boards per panel | 8 |
| Base board | `fab/pcb/base-gerbers.zip` | PCB, 448 × 50 mm | 1 |
| Tube cap | `fab/print/tube_cap.stl` | 3D print | 8 |
| Case | `fab/print/lid_*.stl`, `tray_*.stl` | 3D print, 3 sections each | 1 |

`*_1tube` laser files make one tube, so cut those first as a test.
`*_fill` files have the numerals as filled strokes for raster engraving.

| ![One tube's clear sheet](docs/img/laser_clear_1tube.png) | ![Printed case with the tube caps](docs/img/case_assembled.png) |
|---|---|
| One tube's panels and top disc: red is cut, blue is engrave | Printed case, 455 × 57 × 25 mm, with the eight tube caps |

## Where to read next

- [docs/build.md](docs/build.md): ordering, cutting, soldering and assembly, step by step.
- [docs/sourcing.md](docs/sourcing.md): where to buy each part in Taiwan, with search keywords.
- [docs/cost.md](docs/cost.md): about NT$2,800 for one meter, about NT$1,300 each for ten.
- [docs/design.md](docs/design.md): sizes, the reasons behind them, and the open risks.
- `viewer/index.html`: the 3D prototype, the wiring picture and the tube board picture.

## Repository

```
cad/            the generators (run with uv)
  variants.py     every size, and the fit checks       <- change numbers here
  glyphs.py       the single-stroke numerals
  laser.py        -> fab/laser/
  case.py         -> fab/print/
  pictorial.py    -> docs/img/wiring_base.*, assembly_tube.*
  schematic.py    -> docs/img/schematic_tube.*
  cost.py         -> docs/cost.md
pcb/            the KiCad generators (run with the system python) and their boards
  gen_tube_board.py, gen_base_board.py, export_fab.py, render_docs.py, kicad_util.py
  tube.kicad_pcb, tube_panel.kicad_pcb, base.kicad_pcb, divergence.pretty/
fab/            everything you send to a machine: laser/, pcb/, print/
firmware/       ESP32-C3 sketch (tube_map.h is generated from the tube board)
viewer/         template.html + build_viewer.py -> index.html
docs/           the guides above and their pictures
tools/check.py  consistency checks
```

## Regenerating

```sh
make            # everything, then the checks
make check      # only the checks
```

You need `uv`, KiCad 10 (for `python3 -c "import pcbnew"` and `kicad-cli`) and
`rsvg-convert`. The generated files are committed, so you only need these to change the
design. Output is reproducible: running `make` twice leaves `git status` clean.

To size the stack for another container, edit or add a variant in `cad/variants.py`.
`uv run cad/laser.py --variant jar` writes the laser files for the glass-jar alternative
to `build/alt/jar/`.

## What is not verified

- **No part has been made.** Fits between tube, cap, board and panels are calculated.
  Print one tube cap and cut one tube's panels before making eight.
- **Brightness and evenness.** One LED lights a numeral 25 mm wide from a 2.4 mm inlet.
  Test one panel over an LED strip first, with both the scored and the filled numerals.
- **The acrylic tube's real bore.** The stack allows for a bore 1.6 mm under the nominal
  41 mm. Measure the tube when it arrives.
- **The ESP32-C3 SuperMini footprint.** It assumes the two pin rows are 15.24 mm apart
  and uses the pin order from the espboards.dev pinout. Measure a module before
  ordering the base board.
- **Prices.** JLCPCB's prices for the long base board and the panels are estimates.
- **Factory placement files.** `fab/pcb/*-cpl.csv` follows the usual KiCad-to-JLCPCB
  rotation rule, but JLCPCB's own library can turn a part. Check their placement preview.
- **Firmware.** `firmware/divergence_meter` has not been compiled or flashed.
