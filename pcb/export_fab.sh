#!/usr/bin/env bash
# Export JLCPCB-ready gerbers + drill for the 3x3 panel (and the single board) of a variant.
#   ./pcb/export_fab.sh nixie
set -euo pipefail
V=${1:-nixie}
cd "$(dirname "$0")/$V"
for B in panel3x3 tube base; do
  [ -f "$B.kicad_pcb" ] || continue
  OUT=fab/$B
  rm -rf "$OUT"; mkdir -p "$OUT"
  kicad-cli pcb export gerbers --no-x2 --subtract-soldermask \
    --layers F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts \
    -o "$OUT/" "$B.kicad_pcb" >/dev/null
  kicad-cli pcb export drill --format excellon --excellon-separate-th \
    --generate-map --map-format gerberx2 -o "$OUT/" "$B.kicad_pcb" >/dev/null
  (cd "fab/$B" && rm -f "../$B-gerbers.zip" && python3 -m zipfile -c "../$B-gerbers.zip" *)
  echo "fab/$B-gerbers.zip"
done
