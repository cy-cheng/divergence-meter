"""Consistency checks across everything that is generated.

    uv run tools/check.py        (also the last step of `make`)

1. every variant passes its fit checks, and they all share the tube and base boards
2. the three boards pass KiCad's design rule check: 0 violations, 0 unconnected
3. the wiring picture shows exactly the base board's netlist
4. the firmware's symbol table matches the tube board's data chain
5. the fabrication outputs exist and the printed parts are closed solids
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cad"))

import pictorial  # noqa: E402
import variants  # noqa: E402

failures: list[str] = []


def check(ok: bool, what: str) -> None:
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        failures.append(what)


def drc(board: str) -> tuple[int, int]:
    rpt = ROOT / "build" / "drc" / f"{board}.json"
    rpt.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-error", "-o", str(rpt),
                    str(ROOT / "pcb" / f"{board}.kicad_pcb")], capture_output=True, text=True)
    j = json.loads(rpt.read_text())
    return len(j.get("violations", [])), len(j.get("unconnected_items", []))


def stl_is_closed(path: Path) -> bool:
    """Every edge of a watertight triangle mesh is used exactly twice."""
    raw = path.read_bytes()
    n = struct.unpack_from("<I", raw, 80)[0]
    edges: dict[tuple, int] = {}
    for i in range(n):
        v = struct.unpack_from("<9f", raw, 84 + i * 50 + 12)
        pts = [tuple(round(c, 4) for c in v[k:k + 3]) for k in (0, 3, 6)]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = tuple(sorted((pts[a], pts[b])))
            edges[e] = edges.get(e, 0) + 1
    return n > 0 and all(c == 2 for c in edges.values())


def main() -> None:
    print("sizes")
    data = variants.load()
    for v in data["variants"]:
        bad = [k for k, ok in v["derived"]["checks"].items() if not ok]
        check(not bad, f"{v['id']}: fit checks" + (f" ({'; '.join(bad)})" if bad else ""))
    check(variants.boards_shared(data), "all variants share the tube board and the socket spacing")

    print("boards")
    for board in ("tube", "tube_panel", "base"):
        nv, nu = drc(board)
        check(nv == 0 and nu == 0, f"{board}: DRC {nv} violations, {nu} unconnected")

    print("pictures and firmware")
    tinfo, binfo = pictorial.load_info()
    _, drawn = pictorial.base_wiring(tinfo, binfo)
    errs = pictorial.netlist_errors(drawn, binfo)
    check(not errs, f"wiring picture = base board netlist ({len(drawn)} nets)" + ("".join("\n          " + e for e in errs)))
    fw = (ROOT / "firmware" / "divergence_meter" / "tube_map.h").read_text()
    table = [int(x) for x in re.search(r"SYMBOL_LED\[11\] = \{([^}]*)\}", fw).group(1).split(",")]
    want = [tinfo["chain_symbols"].index(c) for c in "0123456789."]
    check(table == want, "firmware tube_map.h matches the tube board's data chain")

    print("fabrication files")
    need = ["fab/pcb/tube-gerbers.zip", "fab/pcb/tube_panel-gerbers.zip", "fab/pcb/base-gerbers.zip",
            "fab/pcb/tube_panel-bom.csv", "fab/pcb/tube_panel-cpl.csv"]
    need += [str(p.relative_to(ROOT)) for p in sorted((ROOT / "fab" / "laser").glob("*.svg"))]
    check(all((ROOT / f).exists() for f in need) and len(need) > 8, f"{len(need)} PCB and laser files present")
    stls = sorted((ROOT / "fab" / "print").glob("*.stl"))
    for p in stls:
        check(stl_is_closed(p), f"{p.name}: closed solid")
    check(len(stls) == 7, f"{len(stls)} printable parts")

    print(f"\n{'ALL CHECKS PASSED' if not failures else str(len(failures)) + ' CHECK(S) FAILED'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
