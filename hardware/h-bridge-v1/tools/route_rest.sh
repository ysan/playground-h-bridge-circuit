# まだつながっていない線を Freerouting で引き、ベタを塗り直す (コンテナの外から実行)
#   使い方: FR=<freerouting.jar のフォルダ> sh h-bridge-v1/tools/route_rest.sh <作業フォルダ>
#   作業フォルダには h-bridge-v1.kicad_pcb と、プロジェクトのファイル (kicad_pro、kicad_sch、fp-lib-table、.pretty) を置く
# すでに引いてある線は残る。裏をなるべく使わない重みを足す (dsn_prefer_top.py)
set -e
cd "$(dirname "$0")/../.."
FR=${FR:-/tmp/freerouting}
W=$1
K="docker run --rm -v $PWD:/work:Z -w /work/$W kicad/kicad:10.0.8"
# Power の残りの枝は 0.6mm で引く (DSN に書き出すときだけ、ネットクラスの値を変える)
$K python3 -c '
import pcbnew
b=pcbnew.LoadBoard("h-bridge-v1.kicad_pcb")
pw=b.GetDesignSettings().m_NetSettings.GetNetClassByName("Power")
pw.SetTrackWidth(pcbnew.FromMM(0.6)); pw.SetViaDiameter(pcbnew.FromMM(0.8)); pw.SetViaDrill(pcbnew.FromMM(0.4))
pcbnew.ExportSpecctraDSN(b, "h-bridge-v1.dsn")' 2>&1 | grep -v swig || true
python3 tools/dsn_prefer_top.py $W/h-bridge-v1.dsn $FR/h.dsn
docker run --rm -v "$FR":/fr:Z -w /fr eclipse-temurin:25-jre java -Dgui.enabled=false -jar /fr/freerouting.jar -de h.dsn -do h.ses -mp 40 2>&1 | grep -E "Auto-routing stage completed|Step slide" || true
cp $FR/h.ses $W/h-bridge-v1.ses
$K python3 -c '
import pcbnew
b=pcbnew.LoadBoard("h-bridge-v1.kicad_pcb")
pcbnew.ImportSpecctraSES(b, "h-bridge-v1.ses")
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save("h-bridge-v1.kicad_pcb")' 2>&1 | grep -v swig || true
