# v2 の基板を、配置から配線まで作り直す (hardware/ で実行)。出力は out/v2-route/
#   使い方: FR=<freerouting.jar のフォルダ> bash h-bridge-v2/tools/route.sh
# 1. 部品とシルクを並べる  2. 太い線を引く  3. 残りを Freerouting で引く  4. 表の GND のベタを足して DRC
set -e
FR=${FR:?freerouting.jar のフォルダ}; W=out/v2-route; N=h-bridge-v2; MP=${MP:-40}
K="docker run --rm -v $PWD:/work:Z -w /work kicad/kicad:10.0.8"
mkdir -p $W; cp -r $N/$N.kicad_pro $N/$N.kicad_sch $N/fp-lib-table $N/h-bridge.pretty $W/
$K bash -c "python3 h-bridge-v2/tools/make_board.py out/$N.net $W/$N.kicad_pcb && python3 h-bridge-v2/tools/route_power.py $W/$N.kicad_pcb && cd $W && kicad-cli pcb drc --severity-error -o power.rpt $N.kicad_pcb >/dev/null; python3 -c '
import pcbnew
b=pcbnew.LoadBoard(\"$N.kicad_pcb\")
pw=b.GetDesignSettings().m_NetSettings.GetNetClassByName(\"Power\")
pw.SetTrackWidth(pcbnew.FromMM(0.5)); pw.SetViaDiameter(pcbnew.FromMM(0.8)); pw.SetViaDrill(pcbnew.FromMM(0.4))
d=b.GetDesignSettings().m_NetSettings.GetDefaultNetclass(); d.SetTrackWidth(pcbnew.FromMM(0.3)); d.SetViaDiameter(pcbnew.FromMM(0.7)); d.SetViaDrill(pcbnew.FromMM(0.35))
pcbnew.ExportSpecctraDSN(b,\"$N.dsn\")'" 2>&1 | grep -v 'swig\|Warn\|Error: Dir' || true
grep '^\[' $W/power.rpt | grep -v unconnected || echo "power tracks: no errors"
python3 tools/dsn_prefer_top.py $W/$N.dsn $FR/h.dsn
rm -f $FR/h.ses
docker run --rm -v "$FR":/fr:Z -w /fr eclipse-temurin:25-jre java -Dgui.enabled=false -jar /fr/freerouting.jar -de h.dsn -do h.ses -mp $MP > $FR/log.txt 2>&1 || true
grep -E "stage completed|unrouted" $FR/log.txt | tail -3 || true
cp $FR/h.ses $W/$N.ses
$K python3 h-bridge-v2/tools/finish.py $W/$N.kicad_pcb $W/$N.ses 2>&1 | grep -v 'swig\|Warn' || true
