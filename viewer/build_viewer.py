"""Build the 3D viewer page: viewer/template.html + generated data -> viewer/index.html

    uv run viewer/build_viewer.py

Everything the page shows comes from the generators: sizes (cad/variants.py), the exact
panel outlines and numeral strokes that go to the laser (cad/laser.py), the wiring
pictures (cad/pictorial.py, cad/schematic.py), the case (cad/case.py) and the cost
estimate (cad/cost.py).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))

import case  # noqa: E402
import cost  # noqa: E402
import pictorial  # noqa: E402
import schematic  # noqa: E402
import variants  # noqa: E402
from laser import panel_outline, panel_strokes  # noqa: E402

VARIANT_KEYS = ("id", "name", "summary", "recommended", "container", "container_source", "tube_material",
                "tube_od", "tube_wall", "tube_len", "tube_top", "tube_end_t", "wall_assumed",
                "panel_t", "panel_gap", "pcb_t", "mask_t", "comb_t", "base_kind")


def r2(pts):
    return [[round(x, 2), round(y, 2)] for x, y in pts]


def main() -> None:
    data = variants.load()
    tinfo, binfo = pictorial.load_info()
    main_d = variants.get()["derived"]
    n = max(1, int((100 + 2) // (main_d["pcb_d"] + 2)))  # boards per side of the tube panel
    out = {
        "stack_order": data["stack_order"],
        "variants": [],
        "case": case.summary(),
        "cost": cost.summary(),
        "pcb": {"chain": tinfo["chain_symbols"], "panel_n": n * n, "panel_mm": n * main_d["pcb_d"] + (n - 1) * 2,
                "base": binfo["board"]},
    }
    for v in data["variants"]:
        d = v["derived"]
        rec = {k: v[k] for k in VARIANT_KEYS}
        rec["led"] = {k: v["led"][k] for k in ("part", "mount", "body", "lcsc")}
        rec["d"] = d
        rec["glyphs"] = {p["symbol"]: [r2(s) for s in panel_strokes(v, p)] for p in d["panels"]}
        rec["outlines"] = {}
        for p in d["panels"]:
            rec["outlines"].setdefault(f"{p['tab_x']:g}", r2(panel_outline(v, p)))  # same key as JS String(x)
        out["variants"].append(rec)
    pics = pictorial.diagrams()
    html = (ROOT / "viewer" / "template.html").read_text()
    html = (html.replace("/*__DATA__*/null", json.dumps(out, separators=(",", ":"), ensure_ascii=False))
                .replace("/*__PICSTYLE__*/", pictorial.COMMON.strip())
                .replace("/*__BASE__*/", pics["base"])
                .replace("/*__TUBE__*/", pics["tube"] + '<div class="gap"></div>' + schematic.diagram()))
    assert "__" not in "".join(m for m in ("/*__DATA__*/", "/*__BASE__*/", "/*__TUBE__*/", "/*__PICSTYLE__*/") if m in html)
    dst = ROOT / "viewer" / "index.html"
    dst.write_text(html)
    print(f"wrote {dst.relative_to(ROOT)} ({len(html) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
