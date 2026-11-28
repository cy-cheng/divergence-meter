# Build guide

Make **one tube first**. It needs one tube board, one cap, one tube and the two `*_1tube`
laser sheets, and it shows whether the fits and the brightness are right before you make
eight (or eighty).

## 1. Test the light before anything else

1. Cut `fab/laser/clear-2mm_1tube.svg` from 2 mm clear **cast** acrylic. Cast acrylic
   engraves frosty white and glows well. Extruded acrylic engraves clear and glows less.
   - Red lines: cut.
   - Blue lines: vector engrave, low power and fast. A scratch 0.2–0.3 mm wide is enough.
   - Green text: labels. Turn that layer off.
2. Hold one panel's bottom tab on a lit LED (any WS2812 strip) in a dim room.
3. If the numeral is too faint or uneven, cut `clear-2mm_1tube_fill.svg` and compare. Its
   numerals are 1 mm wide filled strokes for raster engraving.

Leave the protective film on while cutting, and write each panel's number on the film.

## 2. Order

See [sourcing.md](sourcing.md) for sellers and [cost.md](cost.md) for prices.

**Circuit boards, from JLCPCB**

| Upload | Settings |
|---|---|
| `fab/pcb/tube_panel-gerbers.zip` | 2 layers, 1.6 mm, black solder mask, "Panel by Customer", 2 columns × 2 rows |
| `fab/pcb/base-gerbers.zip` | 2 layers, 1.6 mm, any colour |

To have the LEDs soldered for you, tick PCB Assembly on the tube panel order:

- Economic assembly, assembly side **Bottom**. If their form will not take this board as
  Economic, Standard assembly does the same job for roughly US$40 more per order.
- BOM: `fab/pcb/tube_panel-bom.csv`. Placement file: `fab/pcb/tube_panel-cpl.csv`.
- In their placement preview, check that each LED sits in its cutout and that its
  chamfered corner matches the corner drawn on the board's bottom fabrication layer.
  Turn on "Confirm Parts Placement" so their engineer checks it too.

If you solder the LEDs yourself, single boards are cheaper than panels: upload
`fab/pcb/tube-gerbers.zip` and order 10.

**Tubes.** Ask the acrylic shop to cut 45 × 2 mm tube into 80 mm lengths. A tolerance of
±0.5 mm is fine. The cut ends are hidden, so they need no polishing.

**Before ordering the base board,** measure the gap between the two pin rows of your
ESP32-C3 SuperMini. The board expects 15.24 mm.

## 3. Laser

| Sheet | Material | Makes |
|---|---|---|
| `clear-2mm_4tubes` (twice per meter) | 2 mm clear cast acrylic | 44 panels and 4 top discs |
| `black-2mm_8tubes` | 2 mm black acrylic | 8 masks and 8 combs |

The mask has a small numeral scored beside each slot: that is the panel that goes there.
Both black plates have two notches, one at the front and one to the right of it as seen
from above. They show which way round and which way up the plate goes.

## 4. Print

| File | Count | Notes |
|---|---:|---|
| `tube_cap.stl` | 8 | Print one first and try a tube in it |
| `lid_left`, `lid_mid`, `lid_right` | 1 each | Already turned top-face-down |
| `tray_left`, `tray_mid`, `tray_right` | 1 each | |

No supports. 0.2 mm layers and 3 walls are enough. If the tube is too loose or too tight
in the cap, change `RIB_GRIP` at the top of `cad/case.py` and run `make case`.

## 5. Solder the tube boards

![Tube board, solder side](img/assembly_tube.png)

Skip the first two steps if JLCPCB fitted the LEDs.

1. LEDs: all 11 go on the underside. Drop each into its cutout with the lens facing away
   from you, chamfered corner to the corner marked on the board. Solder the four legs.
2. The two capacitors.
3. The 4-pin header: plastic on the underside, pins pointing down. Solder on the top and
   trim the stubs short, so the mask can sit flat in front of them.

Test each board before building a tube on it: connect 5 V, ground and data in, and run
any WS2812 test sketch for 11 LEDs.

## 6. Build a tube

Work upside-down. The top plug becomes the base you build on.

1. Glue a comb onto a top disc, centred in the scored ring. Use acrylic cement or a
   clear UV glue. Let it set.
2. Lay that plug on the table, comb up, with its front notch toward you.
3. Peel the film and stand the 11 panels in the comb's slots, top tabs down, engraved
   faces toward the front. From front to back: `. 1 7 4 2 3 5 9 6 0 8`.
4. Lower the mask onto the bottom tabs, scored numerals facing up, notches matching the
   comb's.
5. Slide the tube over the stack until it stands on the top disc.
6. Tack the mask to the tube wall with two small drops of cement, and run a little
   around the joint between the tube and the top disc. The tube is now one sealed unit
   with the light tabs sticking out of its open end.
7. Put a tube board into a cap, parts down, header pins through the slot.
8. Turn the tube upright and lower it into the cap. Turn it gently until all 11 tabs
   drop into their cutouts, then press it down past the ribs until it stands on the board.

## 7. Solder the base board

![What connects to what](img/wiring_base.png)

Solder the small parts first, the tall ones last.

1. Top: the level shifter (U2), the 330 Ω resistor (R1) and the 100 nF capacitor (C3).
2. Top: the eight sockets. Keep them square to the board: tape them down, or plug a tube
   board into each while you solder.
3. Top: the mode button.
4. Underside: the ESP32-C3 SuperMini, with its parts facing away from the board and its
   USB-C socket at the board's edge. Its header pins come up through the board. Solder
   them on the top and trim them.
5. Underside: the 1000 µF capacitor, stripe to the pad marked minus. Lay it flat if it
   is taller than 12 mm.
6. Underside, optional: the 4-pin clock header.

## 8. Assemble

1. Set the three tray sections in a row and lay the base board on their posts.
2. Put the three lid sections on top. The mode button comes up through its hole.
3. Fit the 12 screws through the lid and board into the tray posts. Do not overtighten.
4. Plug in the eight tubes. Each cap sits in its countersunk hole.

## 9. Firmware

`firmware/divergence_meter` is a draft that has not been compiled or run yet.

1. Arduino IDE: install the ESP32 boards package and the FastLED library.
2. Board "ESP32C3 Dev Module", USB CDC On Boot: Enabled.
3. For the clock mode, copy `secrets.example.h` to `secrets.h` and fill in your Wi-Fi.
4. Upload over the USB-C cable. If the upload does not start, hold the mode button while
   plugging the cable in.

The mode button then cycles through a random worldline, the clock and `1.048596`.
