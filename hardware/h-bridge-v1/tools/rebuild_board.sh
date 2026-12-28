# 基板の配線を作り直す (コンテナの外から実行)
# 起点: out/h-bridge.kicad_pcb.before-auto (ユーザーが GUI で配置した基板)
# 1. 配置を直して Power の線を引き、裏を GND のベタにする (route_power_trial.py)
#    取り付け穴を足し、ぶつかる部品をずらす (add_mounting_holes.py)
# 2. DSN に書き出し、裏をなるべく使わない重みを足して、Freerouting で配線 (route_rest.sh)
# 3. 結果を読み戻し、シルクを整える (tidy_silk.py)。出力は out/rebuild/
set -e
cd "$(dirname "$0")/../.."
FR=${FR:-/tmp/freerouting}   # freerouting.jar を置いたフォルダ
W=out/rebuild
rm -rf $W && mkdir -p $W
cp out/h-bridge.kicad_pcb.before-auto $W/h-bridge-v1.kicad_pcb
cp h-bridge-v1/h-bridge-v1.kicad_pro h-bridge-v1/fp-lib-table h-bridge-v1/h-bridge-v1.kicad_sch $W/
cp -r h-bridge-v1/h-bridge.pretty $W/
K="docker run --rm -v $PWD:/work:Z -w /work/$W kicad/kicad:10.0.8"
$K python3 ../../h-bridge-v1/tools/route_power_trial.py h-bridge-v1.kicad_pcb 2>&1 | grep -v swig
$K python3 ../../h-bridge-v1/tools/add_mounting_holes.py h-bridge-v1.kicad_pcb h-bridge-v1.kicad_sch 2>&1 | grep -v swig
FR=$FR sh h-bridge-v1/tools/route_rest.sh $W
$K python3 ../../h-bridge-v1/tools/tidy_silk.py h-bridge-v1.kicad_pcb 2>&1 | grep -v swig || true
$K kicad-cli pcb drc --schematic-parity --severity-all -o drc.rpt h-bridge-v1.kicad_pcb >/dev/null || true
grep -E "^\[" $W/drc.rpt | sort | uniq -c; grep Found $W/drc.rpt
