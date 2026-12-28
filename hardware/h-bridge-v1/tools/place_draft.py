# 基板の部品を、ブロックごとに大まかに並べる (配置の下書き)
# 使い方: python3 place_draft.py <入力.kicad_pcb> <出力.kicad_pcb>
# 座標は、基板の左上を (0, 0) とした mm。値は部品の外形 (枠) の中心
import sys, pcbnew

OX, OY = 100.0, 60.0          # 基板の左上の位置
W, H = 100.0, 80.0            # 基板の大きさ

P = {
    # 上の端: 12V の入り口、モーター、大きなコンデンサ
    "J1": (40, 7, 0), "J2": (60, 7, 0), "C7": (26, 8, 0), "C8": (74, 8, 0),
    # MOSFET の列と、共通のシャント
    "Q1": (14, 20, 0), "Q2": (28, 20, 0), "Q4": (72, 20, 0), "Q3": (86, 20, 0),
    "R17": (50, 20, 0),
    # ハーフブリッジ A (左)
    "R1": (12, 31, 90), "R3": (16, 31, 90), "R2": (26, 31, 90), "R4": (30, 31, 90),
    "U2": (20, 44, 0), "C1": (8, 44, 90), "C3": (32, 44, 90), "C4": (36, 44, 90),
    "D1": (18, 53, 0), "R5": (9, 59, 0), "R6": (24, 59, 0),
    # ハーフブリッジ B (右、A の鏡うつし)
    "R7": (88, 31, 90), "R9": (84, 31, 90), "R8": (74, 31, 90), "R10": (70, 31, 90),
    "U3": (80, 44, 0), "C2": (92, 44, 90), "C5": (68, 44, 90), "C6": (64, 44, 90),
    "D2": (82, 53, 0), "R11": (91, 59, 0), "R12": (76, 59, 0),
    # ATtiny のまわり (まん中)
    "U1": (50, 40, 0), "C9": (50, 33, 0), "R14": (50, 50, 0), "R13": (50, 54, 0),
    "D3": (42, 59, 0),
    # 下の端: USB シリアル、スイッチ、EXT、電流の検出、5V の電源
    "J3": (10, 74, 90), "SW1": (22, 70, 0), "D5": (36, 66, 0), "R16": (36, 72, 0),
    "J5": (55, 75, 90), "R18": (66, 66, 0), "C12": (76, 66, 0), "J7": (68, 75, 90),
    "JP1": (78, 75, 90), "U4": (88, 69, 0), "C10": (94, 75, 90), "C11": (86, 75, 90),
    # テストポイント
    "TP1": (38, 33, 0), "TP2": (62, 33, 0), "TP3": (60, 60, 0),
    "TP4": (49, 12, 0), "TP5": (41, 44, 0),
    "TP6": (4, 52, 0), "TP7": (30, 53, 0), "TP8": (96, 52, 0), "TP9": (70, 53, 0),
    "TP10": (21, 12, 0), "TP11": (79, 12, 0), "TP12": (4, 36, 0), "TP13": (96, 36, 0),
    "TP14": (7, 27, 0), "TP15": (34, 27, 0), "TP16": (93, 27, 0), "TP17": (66, 27, 0),
    "TP18": (46, 67, 0), "TP19": (50, 26, 0),
}

b = pcbnew.LoadBoard(sys.argv[1])
mm = pcbnew.FromMM
seen = set()
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if ref not in P:
        print("not placed:", ref)
        continue
    seen.add(ref)
    x, y, rot = P[ref]
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    c = fp.GetBoundingBox(False).GetCenter()
    fp.SetPosition(pcbnew.VECTOR2I(mm(OX + x) - c.x, mm(OY + y) - c.y))
for r in sorted(set(P) - seen):
    print("unknown ref:", r)

# 外形 (Edge.Cuts) を描き直す
for d in list(b.GetDrawings()):
    if d.GetLayer() == pcbnew.Edge_Cuts:
        b.Remove(d)
rect = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
rect.SetLayer(pcbnew.Edge_Cuts)
rect.SetWidth(mm(0.1))
rect.SetStart(pcbnew.VECTOR2I(mm(OX), mm(OY)))
rect.SetEnd(pcbnew.VECTOR2I(mm(OX + W), mm(OY + H)))
b.Add(rect)
b.Save(sys.argv[2])
