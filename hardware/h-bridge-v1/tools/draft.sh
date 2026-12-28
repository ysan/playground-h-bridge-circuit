set -e
python3 h-bridge-v1/tools/place_draft.py h-bridge-v1/h-bridge-v1.kicad_pcb out/draft.kicad_pcb
cp h-bridge-v1/fp-lib-table out/ 2>/dev/null || true
kicad-cli pcb drc --severity-all -o out/draft-drc.rpt out/draft.kicad_pcb >/dev/null || true
grep -E "^\[" out/draft-drc.rpt | grep -v unconnected | sort | uniq -c | sort -rn
grep "Found" out/draft-drc.rpt
kicad-cli pcb export svg --layers F.Cu,F.SilkS,F.Fab,F.Courtyard,Edge.Cuts --mode-single --fit-page-to-board --exclude-drawing-sheet -o out/draft.svg out/draft.kicad_pcb >/dev/null
