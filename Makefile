# Divergence meter: regenerate every output from cad/variants.py.
#
#   make          everything, in dependency order, then the checks
#   make check    fit checks, board DRC, picture-vs-netlist, firmware map
#   make clean    remove build/ (scratch files only; fab/ and docs/ are kept)
#
# Two Pythons are involved: `uv run` for the CAD scripts (their packages are in
# pyproject.toml) and the system python3 for the KiCad scripts (they need pcbnew).

UV   := uv run
KIPY := python3

.PHONY: all sizes laser boards fab case docs viewer check clean

all: sizes laser boards fab case docs viewer check

sizes:            ## print the sizes and run the fit checks
	$(UV) cad/variants.py

laser:            ## fab/laser/*.svg, *.dxf
	$(UV) cad/laser.py

boards:           ## pcb/*.kicad_pcb, pcb/*_info.json, firmware tube map
	$(KIPY) pcb/gen_tube_board.py
	$(KIPY) pcb/gen_base_board.py

fab: boards       ## fab/pcb/*-gerbers.zip, BOM and placement files
	$(KIPY) pcb/export_fab.py

case: boards      ## fab/print/*.stl
	$(UV) cad/case.py

docs: boards laser   ## docs/img/*, docs/cost.md
	$(UV) cad/pictorial.py
	$(UV) cad/schematic.py
	$(KIPY) pcb/render_docs.py
	rsvg-convert -d 96 -p 96 -b white fab/laser/clear-2mm_1tube.svg -o docs/img/laser_clear_1tube.png
	rsvg-convert -d 200 -p 200 -b white fab/laser/black-2mm_1tube.svg -o docs/img/laser_black_1tube.png
	$(UV) cad/cost.py

viewer: boards case   ## viewer/index.html
	$(UV) viewer/build_viewer.py

check:
	$(UV) tools/check.py

clean:
	rm -rf build
