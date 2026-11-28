"""Inject the generated geometry into viewer/template.html -> viewer/index.html

    uv run cad/variants.py && uv run viewer/build_viewer.py

The viewer draws exactly the panel outlines and numeral strokes that go to the laser.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))

from laser import panel_outline, panel_strokes  # noqa: E402
from pictorial import COMMON as PIC_COMMON, diagrams as pictorial  # noqa: E402
from wiring import diagrams  # noqa: E402


def r2(pts):
    return [[round(x, 2), round(y, 2)] for x, y in pts]


def main() -> None:
    data = json.loads((ROOT / "build" / "variants.json").read_text())
    case_json = ROOT / "build" / "case.json"
    out = {"stack_order": data["stack_order"], "variants": [],
           "case": json.loads(case_json.read_text()) if case_json.exists() else None}
    for v in data["variants"]:
        d = v["derived"]
        glyphs = {}
        for p in d["panels"]:
            glyphs[p["symbol"]] = [r2(s) for s in panel_strokes(v, p)]
        outlines = {}
        for p in d["panels"]:
            outlines.setdefault(f"{p['tab_x']:g}", r2(panel_outline(v, p)))  # same key as JS String(x)
        tube_info = ROOT / "pcb" / v["id"] / "tube_info.json"
        out["variants"].append({
            "id": v["id"], "name": v["name"], "summary": v["summary"], "recommended": v["recommended"],
            "container": v["container"], "container_source": v["container_source"],
            "glass_od": v["glass_od"], "glass_wall": v["glass_wall"], "glass_len": v["glass_len"],
            "glass_top": v["glass_top"], "glass_end_t": v["glass_end_t"],
            "panel_t": v["panel_t"], "panel_gap": v["panel_gap"], "pcb_t": v["pcb_t"],
            "mask_t": v["mask_t"], "comb_t": v["comb_t"], "base_kind": v["base_kind"],
            "led": {k: v["led"][k] for k in ("part", "mount", "body", "hand_solder", "lcsc", "note")},
            "d": d, "glyphs": glyphs, "outlines": outlines,
            "pcb": json.loads(tube_info.read_text()) if tube_info.exists() else None,
        })
    tpl = (ROOT / "viewer" / "template.html").read_text()
    dg, pic = diagrams(), pictorial()
    html = (tpl.replace("/*__DATA__*/null", json.dumps(out, separators=(",", ":"), ensure_ascii=False))
               .replace("/*__PICSTYLE__*/", PIC_COMMON)
               .replace("/*__BASE__*/", pic["base"])
               .replace("/*__TUBE__*/", pic["tube"] + '<div style="height:28px"></div>' + dg["tube"]))
    dst = ROOT / "viewer" / "index.html"
    dst.write_text(html)
    print(f"wrote {dst.relative_to(ROOT)} ({len(html) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
