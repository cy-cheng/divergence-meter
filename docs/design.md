# Design

All dimensions are in millimetres and come from `cad/variants.py`. Run
`uv run cad/variants.py` to print them with the fit checks.

## One tube

```
        ┌───────────────┐  top disc, 2 mm clear acrylic, Ø45        z 81.6 – 83.6
        │ ┌───────────┐ │  comb, 2 mm black acrylic, glued under it   79.6 – 81.6
        │ │ | | | | | │ │
        │ │ | | | | | │ │  11 panels, 2 mm clear acrylic, 28.5 × 80
        │ │ | | | | | │ │  numeral 25.5 × 51                          22.7 – 73.7
        │ │ | | | | | │ │
   ┌────┤ │ | | | | | │ ├────┐  printed cap, Ø50, grips the tube      up to 10.6
   │    │ └─┬─┬─┬─┬─┬─┘ │    │  mask, 2 mm black acrylic, Ø40.6       1.6 – 3.6
   │    ══════════════════   │  tube board, Ø44.6, LEDs underneath    0 – 1.6
   │      ▔ ▔ ▔ ▔ ▔  ║║║║    │  header pins, down into the socket
   └─────────────────╨╨╨╨────┘                                        down to −4.8
```

The tube is clear acrylic, 45 mm outside and 41 mm bore, cut to 80 mm.

| Height (z) | |
|---:|---|
| 83.6 | top of the tube |
| 79.3 | top of the panel bodies; they have 0.3 mm of play under the comb |
| 22.7 – 73.7 | numeral |
| 10.6 | top of the cap |
| 3.6 | panels stand on the mask |
| 1.1 | tip of each panel's light tab, 0.5 mm into its LED cutout |
| 0 | underside of the tube board |
| −2.6 | top of the socket, inside the cap |
| −3.6 | top of the case lid |
| −11.1 | top of the base board |
| −29 | table |

### Why these choices

- **2 mm panels.** Eleven of them with 0.5 mm air gaps make a stack 27 mm deep. Inside a
  41 mm bore that leaves room for panels 28.5 mm wide. In a 30 mm tube the same stack
  would not fit at all, which is why the slim tubes needed 1 mm acrylic.
- **Air gaps.** Light stays inside a panel only while its faces touch air. The mask and
  the comb hold the panels 0.5 mm apart at both ends.
- **One LED per panel, under the board.** The SK6812MINI-E is a reverse-mount LED: its
  body sits in a cutout and its lens points up through the board. It has legs, so it can
  be hand-soldered. Each panel's bottom tab drops through the mask into that cutout.
- **Two LED columns.** The LEDs are 3.4 mm wide but the panels are 2.5 mm apart, so the
  tabs alternate between two columns 8 mm apart. The inlet is then at most 4 mm off
  centre, which keeps a wide numeral evenly lit.
- **Laser-cut top.** The comb is glued under a clear disc the size of the tube. The disc
  closes the tube and the comb holds the panel tops, so the stack hangs together as one
  unit once the mask is tacked into the tube's other end.
- **Printed cap with crush ribs.** The tube board and the tube drop into one straight bore
  from above. Three thin ribs grip the tube, and the tube's rim clamps the board against
  a ledge. The cap's foot is chamfered and sits in a countersunk hole in the lid, which
  centres it and lets the lid print flat-side-down without supports.

### Order of the panels

Front to back: `. 1 7 4 2 3 5 9 6 0 8`. The light, open numerals are in front and the
heavy ones (0 and 8) at the back, where they block the others least. The decimal point is
at the lower right of the front panel.

## Tube board

Ø44.6 mm, two layers, all parts on the underside.

![Tube board, solder side](img/assembly_tube.png)

- Data enters at the back of one column, runs to the front, crosses over and returns up
  the other column. Both data pins therefore sit next to the header.
- Every LED's supply pad faces the centre line. One 0.6 mm trace on the top layer feeds
  them all, and the rest of the top layer is ground.
- Two capacitors: 10 µF by the header and 100 nF at the far end of the supply trace.
- The header's pin order, seen from above with the front toward you: DI, 5V, G, DO.
- `fab/pcb/tube_panel-gerbers.zip` holds four boards joined by breakaway tabs
  (91 × 91 mm). `fab/pcb/tube-gerbers.zip` is the single board.

The generator (`pcb/gen_tube_board.py`) places and routes the board and writes the data
order to `firmware/divergence_meter/tube_map.h`.

## Base board

448 × 50 mm, two layers. The top layer is a 5 V fill and the bottom layer a ground fill,
so power needs no traces.

![Base board, top](img/pcb_base_top.png)

| Where | Part |
|---|---|
| Top | 8 sockets, 56 mm apart; 74AHCT1G125 level shifter with 330 Ω and 100 nF; mode button between tubes 1 and 2 |
| Underside | ESP32-C3 SuperMini at the left end, USB-C at the board edge; 1000 µF capacitor; 4-pin header for an optional DS3231 clock |

- GPIO4 → level shifter → 330 Ω → tube 1, then tube to tube.
- GPIO9 is the mode button. It is the same pin as the module's BOOT button, so holding
  it while plugging in the cable starts the bootloader.
- GPIO5 and GPIO6 are SDA and SCL on the clock header.
- The whole meter is powered through the module's USB-C socket. One lit panel per tube
  draws about 0.15 A in total. The firmware caps the LEDs at 1 A.

`docs/img/wiring_base.png` shows every connection. `tools/check.py` compares that picture
with the board's netlist, so the two cannot drift apart.

## Case

454.8 × 56.8 × 25.4 mm, printed in three sections per shell so that the longest part is
171 mm. Twelve M3 × 20 countersunk screws pass through the lid and the base board into
posts in the tray. The board holds the sections in line.

![Case sections](img/case_sections.png)

The lid is a flat plate with eight countersunk holes. Each socket rises through its hole
into the cap above it.

## The glass jar alternative

The `jar` variant in `cad/variants.py` is your 47 mm bamboo-lid jar, used upside-down.
It uses the same boards and the same 56 mm spacing. Only sizes exist for it:

- The panel stack needs a 41 mm opening. Measure the jar's mouth first.
- The bamboo lid would need a slot for the header and a seat for the tube board. That
  part is not designed.

## Optional mesh sleeve

The reference build has a dark perforated sleeve inside each tube, which hides the unlit
panels and gives the dotted nixie look. The viewer can show one ("Mesh sleeve"). It is
not part of this design yet: a sleeve would be about 127 × 75 mm of thin perforated sheet
or printed transparency, rolled inside the tube around the stack.

## Open risks

The list in the README is the short version. In order of how much they could hurt:

1. Evenness of the light across a 25 mm wide numeral from one LED. Test before cutting 88
   panels. If the far corners are dim, the fixes are filled strokes, a rougher inlet edge,
   or a narrower numeral (`digit_aspect` in `cad/variants.py`).
2. The printed fits: the cap's grip on the tube, the socket height inside the cap, the
   lid's countersunk seats. All are single numbers at the top of `cad/case.py`.
3. The ESP32-C3 SuperMini's footprint on the base board.
4. Clone LEDs with a different pin order. The footprint follows the Opsco datasheet.
