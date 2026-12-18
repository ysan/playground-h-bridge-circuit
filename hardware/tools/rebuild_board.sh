# 基板の配線を作り直す (コンテナの外から実行)
# 起点: out/h-bridge.kicad_pcb.before-auto (ユーザーが GUI で配置した基板)
# 1. 配置を直して Power の線を引き、裏を GND のベタにする (route_power_trial.py)
# 2. DSN に書き出し、裏をなるべく使わない重みを足して (dsn_prefer_top.py)、Freerouting で配線
# 3. 結果を読み戻し、シルクを整える (tidy_silk.py)。出力は out/rebuild/
set -e
cd "$(dirname "$0")/.."
FR=${FR:-/tmp/freerouting}   # freerouting.jar を置いたフォルダ
W=out/rebuild
rm -rf $W && mkdir -p $W
cp out/h-bridge.kicad_pcb.before-auto $W/h-bridge.kicad_pcb
cp h-bridge/h-bridge.kicad_pro h-bridge/fp-lib-table h-bridge/h-bridge.kicad_sch $W/
cp -r h-bridge/h-bridge.pretty $W/
K="docker run --rm -v $PWD:/work:Z -w /work/$W kicad/kicad:10.0.8"
$K python3 ../../tools/route_power_trial.py h-bridge.kicad_pcb 2>&1 | grep -v swig
$K python3 -c '
import pcbnew
b=pcbnew.LoadBoard("h-bridge.kicad_pcb")
pw=b.GetDesignSettings().m_NetSettings.GetNetClassByName("Power")
pw.SetTrackWidth(pcbnew.FromMM(0.6)); pw.SetViaDiameter(pcbnew.FromMM(0.8)); pw.SetViaDrill(pcbnew.FromMM(0.4))
pcbnew.ExportSpecctraDSN(b, "h-bridge.dsn")' 2>&1 | grep -v swig || true
python3 tools/dsn_prefer_top.py $W/h-bridge.dsn $FR/h.dsn
docker run --rm -v "$FR":/fr:Z -w /fr eclipse-temurin:25-jre java -Dgui.enabled=false -jar /fr/freerouting.jar -de h.dsn -do h.ses -mp 40 2>&1 | grep -E "Auto-routing stage completed|Step slide" || true
cp $FR/h.ses $W/h-bridge.ses
$K python3 -c '
import pcbnew
b=pcbnew.LoadBoard("h-bridge.kicad_pcb")
pcbnew.ImportSpecctraSES(b, "h-bridge.ses")
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save("h-bridge.kicad_pcb")' 2>&1 | grep -v swig || true
$K python3 ../../tools/tidy_silk.py h-bridge.kicad_pcb 2>&1 | grep -v swig || true
$K kicad-cli pcb drc --schematic-parity --severity-all -o drc.rpt h-bridge.kicad_pcb >/dev/null || true
grep -E "^\[" $W/drc.rpt | sort | uniq -c; grep Found $W/drc.rpt
