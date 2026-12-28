# シルク (部品番号) の重なりを直し、値の表示を消す
# 使い方 (コンテナの中): python3 tidy_silk.py <基板.kicad_pcb>
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
mm = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(mm(x), mm(y))
FPS = {f.GetReference(): f for f in b.GetFootprints()}

# 値 (F.Fab の層。基板には印刷されない) の表示を消す。画面が読みやすくなる
for f in FPS.values():
    f.Value().SetVisible(False)

def ref_at(r, x, y, angle=0, size=None):
    t = FPS[r].Reference()
    t.SetPosition(V(x, y))
    t.SetTextAngleDegrees(angle)
    if size:
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))

# 立てて付けた抵抗: 番号を縦書きにして、外側の横に置く
YM = 86.27
for r, x in [("R1", 109.71), ("R3", 118.29), ("R4", 124.4), ("R2", 132.98),
             ("R8", 167.02), ("R10", 175.6), ("R9", 181.71), ("R7", 190.29)]:
    ref_at(r, x, YM, 90, 0.8)
# IRS2003 の電源のコンデンサ: 番号を上に
for r, x in [("C3", 132.0), ("C4", 136.0), ("C6", 164.0), ("C5", 168.0)]:
    ref_at(r, x, 89.6, 0, 0.8)
# バスの 0.1u (Q のあいだ): 番号を上に
ref_at("C14", 121.3, 78.4, 0, 0.8)
ref_at("C8", 178.7, 78.4, 0, 0.8)
# ATtiny のまわり
ref_at("TP6", 153.2, 89.0, 0, 0.8)
ref_at("C9", 150.0, 93.0, 0, 0.8)
ref_at("R14", 150.0, 110.0, 0, 0.8)
ref_at("R13", 150.0, 114.0, 0, 0.8)
u1 = FPS["U1"].GetPosition()
ref_at("U1", pcbnew.ToMM(u1.x), pcbnew.ToMM(u1.y), 90, 0.8)
b.Save(sys.argv[1])
