#!/usr/bin/env python3
"""Fabrication files for the three boards -> fab/pcb/

    python3 pcb/export_fab.py            (system python: needs KiCad's pcbnew + kicad-cli)

    <board>-gerbers.zip     gerbers + drill files, ready to upload (JLCPCB and others)
    tube*-bom.csv, -cpl.csv parts list and placement file for SMT assembly of the LEDs and
                            capacitors (JLCPCB column names)

The zips are reproducible: creation dates are stripped and members get a fixed timestamp,
so regenerating an unchanged board leaves the repository clean.
"""
from __future__ import annotations

import csv
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pcbnew as P

from kicad_util import ROOT

BOARDS = ("tube", "tube_panel", "base")
LAYERS = "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts"
LCSC = {"SK6812MINI-E": "C5149201", "100nF": "C49678", "10uF": "C15850"}
FOOTPRINT = {"SK6812MINI-E": "SK6812MINI-E reverse mount", "100nF": "0805", "10uF": "0805"}
DATE = re.compile(rb"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:?\d{2})?")


def gerber_zip(name: str, out: Path) -> Path:
    src = ROOT / "pcb" / f"{name}.kicad_pcb"
    dst = out / f"{name}-gerbers.zip"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--no-x2", "--subtract-soldermask",
                        "--layers", LAYERS, "-o", tmp + "/", str(src)], check=True, capture_output=True)
        subprocess.run(["kicad-cli", "pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th",
                        "-o", tmp + "/", str(src)], check=True, capture_output=True)
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(Path(tmp).iterdir()):
                if f.suffix == ".gbrjob":
                    continue  # job file: only metadata, and it carries the date
                info = zipfile.ZipInfo(f.name, date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, DATE.sub(b"2026-01-01 00:00:00", f.read_bytes()))
    return dst


def assembly_files(name: str, out: Path) -> int:
    """BOM + placement (CPL) for the SMD parts of a tube board or panel: LEDs and capacitors.
    Bottom-side rotation follows the usual KiCad -> JLCPCB conversion, (180 - angle) mod 360;
    JLCPCB's own library can still turn a part, so check their placement preview."""
    board = P.LoadBoard(str(ROOT / "pcb" / f"{name}.kicad_pcb"))
    rows, groups = [], {}
    for fp in sorted(board.GetFootprints(), key=lambda f: (f.GetReference()[0], int(f.GetReference()[1:] or 0))
                     if f.GetReference()[1:].isdigit() else (f.GetReference(), 0)):
        ref, val = fp.GetReference(), fp.GetValue()
        if val not in LCSC:
            continue
        pos = fp.GetPosition()
        rot = fp.GetOrientationDegrees()
        bottom = fp.IsFlipped()
        rows.append([ref, f"{P.ToMM(pos.x):.3f}mm", f"{-P.ToMM(pos.y):.3f}mm", "Bottom" if bottom else "Top",
                     f"{((180 - rot) if bottom else rot) % 360:.0f}"])
        groups.setdefault(val, []).append(ref)
    with open(out / f"{name}-cpl.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(rows)
    with open(out / f"{name}-bom.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for val, refs in groups.items():
            w.writerow([val, ",".join(refs), FOOTPRINT[val], LCSC[val]])
    return len(rows)


def main() -> None:
    out = ROOT / "fab" / "pcb"
    out.mkdir(parents=True, exist_ok=True)
    for name in BOARDS:
        z = gerber_zip(name, out)
        note = ""
        if name.startswith("tube"):
            note = f"  + BOM/CPL for {assembly_files(name, out)} parts"
        print(f"{z.relative_to(ROOT)}{note}")


if __name__ == "__main__":
    main()
