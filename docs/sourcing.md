# Where to buy

Prices and listings were looked up on 2026-11-29. Shop pages change, so treat them as a
starting point. Shopee blocks automated reading, so its listings below come from the
price-comparison sites BigGo and Feebee and were not opened one by one.

## The tube: clear acrylic, 45 mm outside, 2 mm wall

You need 8 pieces of 80 mm per meter. The cheapest way found is two 35 cm pieces from
Shopee (NT$220 for all eight tubes), sawn by hand into four tubes each. A 2 m stick gives about 22.

| Seller | What | Price | Notes |
|---|---|---:|---|
| Shopee, CHINGMAO PLASTIC 工廠直營 | 45 × 41 mm, 5–40 cm in 5 cm steps | 5 cm NT$25, 10 cm NT$39, 35 cm NT$110, 40 cm NT$120 | [Listing](https://shopee.tw/product/13325398/23361509586), prices seen 2026-12-24. Buying eight 10 cm pieces needs no cutting but costs NT$312 and makes the tube 100 mm tall. The listing says custom lengths are possible: ask by chat for 8 cm. |
| 壓克力易購網 acrylicmall.com.tw | Extruded 45 × 2 mm (bore 41), 2 m | NT$506 | [Product page](https://acrylicmall.com.tw/product-info.asp?id=2322). Cuts to length on request; the fee depends on the number of cuts and is quoted with the order. Delivered as two 1 m pieces unless you ask otherwise. Pay by ATM transfer. |
| 壓克力易購網 | Cast 45 × 2 mm, 1 m | NT$365 | Same shop, [cast tubes](https://acrylicmall.com.tw/product-list.asp?type=290&kind=867). Dearer per metre, and cast tube varies more in diameter. |
| 星銘 SME Acrylic | Cast 45 mm, wall 2–5 mm, 1 or 1.2 m | ask | [Spec table](https://www.smeacrylic.com.tw/CH/products-detail.aspx?id=45). Cuts to ±0.5 mm. Order by enquiry, phone 02-2764-9981. |
| 昭翔 JSplas | Extruded 45 mm, 2 m | ask | [Catalogue](https://www.jsplas.com/products_detail/45.htm). A manufacturer with a minimum order; useful for larger batches. |

Extruded tube is the better choice here: it is cheaper and its diameter is more even.

**Glass test tubes** exist on Shopee too (search `平底試管 大口徑` or `翻口試管`), but the ones wide
enough are 50 × 100 mm at NT$143–160 each, so eight cost over NT$1,100 and stand 20 mm taller.

**Search keywords** (Shopee, Ruten, Google):

- `壓克力管 外徑45mm 內徑41mm`
- `透明壓克力圓管 45mm 2mm 裁切`
- `壓克力空心管 外徑45 客製裁切`
- `PMMA 透明管 45x41`

**Other sizes that exist**, if you want a different look: 40 × 2 (NT$484 per 2 m) and
50 × 2 (NT$564 per 2 m) at 壓克力易購網. Change `tube_od` and `tube_wall` in
`cad/variants.py` and run `make`; the fit checks say whether the stack still fits.

### The top

The design uses a laser-cut disc (free, from the same clear sheet as the panels).

A domed top would look more like a real nixie. Clear acrylic hemispheres exist, but the
30 mm ones on Shopee were listed at NT$145–241 each and nobody listed a 45 mm one, so a
dome would cost more than the rest of the tube. Keywords, if you want to look:
`壓克力半球 透明 45mm`, `亞克力半圓球罩 無邊`.

### Your glass jar

The 47 mm bamboo-lid jar also works with these boards (see the `jar` variant). Measure
the mouth first: the panel stack needs a 41 mm opening.

## Acrylic sheet

| Sheet | Per meter | Keywords |
|---|---|---|
| 2 mm clear **cast** acrylic | two pieces of 41 × 36 cm | `壓克力板 透明 2mm 鑄造`, `壓克力板 2mm 裁切` |
| 2 mm black acrylic | 18 × 19 cm | `壓克力板 黑色 2mm` |

Ask for cast (鑄造 / 澆鑄) sheet for the clear panels. Extruded (押出) sheet engraves
almost clear and glows much less. 壓克力易購網 sells sheet too.

Acrylic cement for the tube tops: `壓克力膠`, `壓克力專用接著劑`.

## Circuit boards and LEDs

| Part | Where | Notes |
|---|---|---|
| Both boards | [JLCPCB](https://jlcpcb.com) | Upload the zips in `fab/pcb/`. Settings are in [build.md](build.md). |
| SK6812MINI-E LED | [LCSC C5149201](https://www.lcsc.com/product-detail/C5149201.html) | About US$0.07 each in small quantities. JLCPCB can fit them from the same stock. Keywords: `SK6812 MINI-E`, `SK6812MINI-E 反貼`. |

Make sure the LED is the **MINI-E** with four legs. The plain SK6812 MINI and the
WS2812B have a different shape and will not fit.

## Small parts

Checked on Shopee on 2026-12-24: the ESP32-C3 SuperMini (NT$85–100), 1×4 female headers,
2 mm clear acrylic sheet and the SK6812 MINI-E LED (100 pieces for NT$147–251) are listed.
The 74AHCT1G125 is **not** on Shopee: order it from LCSC, Mouser or DigiKey. The other
parts are ordinary stock items but were not looked up one by one.

| Part | Per meter | Keywords |
|---|---:|---|
| ESP32-C3 SuperMini | 1 | `ESP32-C3 SuperMini`, `ESP32 C3 開發板 Type-C` |
| 74AHCT1G125, SOT-23-5 | 1 | `74AHCT1G125` (LCSC also stocks it) |
| 330 Ω and 100 nF, 0805 | 1 + 1 | `0805 電阻 330R`, `0805 電容 100nF` |
| 10 µF and 100 nF, 0805 | 8 + 8 | for the tube boards, unless JLCPCB fits them |
| 1000 µF 10 V electrolytic, 8 × 12 mm | 1 | `電解電容 1000uF 10V` |
| 6 × 6 mm tactile switch, 9.5 mm tall | 1 | `輕觸開關 6x6x9.5` |
| 1×4 female header, 2.54 mm, 8.5 mm tall | 8 | `排母 1x4 2.54`, or cut from `1x40 排母` |
| 1×40 pin header, 2.54 mm | 1 | `排針 1x40 2.54`; cut into fours |
| M3 × 20 countersunk screws | 12 | `M3x20 皿頭螺絲` (self-tapping also works) |
| DS3231 module, optional | 1 | `DS3231 模組` |

## Why the ESP32-C3 SuperMini and not a full-size ESP32

A classic 30- or 38-pin ESP32 board would also drive the LEDs, but it would not make
anything simpler: it still needs the level shifter, it is about three times the size, and
its clones come in several widths, so one footprint would not fit them all. The SuperMini has USB-C, needs no driver,
costs less and has more than enough pins. If you already own classic boards and would
rather use them, the footprint on the base board is the only thing to change.
