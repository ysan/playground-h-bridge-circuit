# 試し: コピーの基板 (out/auto/) で、部品を少し直し、Power の線を引き、裏を GND のベタにする
# 使い方 (コンテナの中、out/auto で): python3 route_power_trial.py h-bridge-v1.kicad_pcb
import sys, pcbnew

F = sys.argv[1]
b = pcbnew.LoadBoard(F)
mm = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(mm(x), mm(y))
FPS = {f.GetReference(): f for f in b.GetFootprints()}
fp = FPS.__getitem__
net = lambda n: b.FindNet(n)


# --- 部品を直す ---
def set_pad1(ref, x, y, rot):
    f = fp(ref)
    f.SetOrientationDegrees(rot)
    p1 = f.FindPadByNumber("1")
    d = p1.GetPosition() - f.GetPosition()
    f.SetPosition(V(x, y) - d)

# Q3、Q4 を 180° 回して、A と鏡うつしにする (ゲートがゲート抵抗の側に来る)
set_pad1("Q3", 188.29, 80.48, 180)   # G 188.29, D 186, S 183.71
# Q2 と Q4 は、ソースがハイ側の MOSFET を向くように置く (C14、C8 をドレインとソースの近くに置くため)
set_pad1("Q2", 130.98, 80.48, 180)   # S 126.4, D 128.69, G 130.98
set_pad1("Q4", 169.02, 80.48, 0)     # G 169.02, D 171.31, S 173.6
# バスのコンデンサを A と B に 100u + 0.1u ずつ置く (C13、C14 は回路図に足した部品)
LIB = "/usr/share/kicad/footprints/Capacitor_THT.pretty"
def add_fp(ref, name, value, sym_uuid, nets):
    if ref in FPS:
        return
    f = pcbnew.FootprintLoad(LIB, name)
    f.SetFPID(pcbnew.LIB_ID("Capacitor_THT", name))
    f.SetReference(ref); f.SetValue(value)
    f.SetPath(pcbnew.KIID_PATH("/" + sym_uuid))
    f.SetSheetname("/"); f.SetSheetfile("h-bridge-v1.kicad_sch")
    b.Add(f); FPS[ref] = f
    for n, nn in nets.items():
        f.FindPadByNumber(n).SetNet(net(nn))
add_fp("C13", "CP_Radial_D5.0mm_P2.00mm", "100u 25V", "94ab3512-2a7f-4680-b6ae-7fd4f3e64392", {"1": "+12V", "2": "GND"})
add_fp("C14", "C_Disc_D5.0mm_W2.5mm_P5.00mm", "0.1u", "9e138639-31b9-487d-afd5-6af13793621a", {"1": "+12V", "2": "/ISENSE"})
fp("C8").FindPadByNumber("2").SetNet(net("/ISENSE"))   # C14、C8 は +12V と ISENSE のあいだ
def set_vertical(ref, x, y_top):   # 縦に置き、1 番 (+12V) を上、2 番 (GND) を下にする
    for rot in (90, 270):
        set_pad1(ref, x, y_top, rot)
        if fp(ref).FindPadByNumber("2").GetPosition().y > fp(ref).FindPadByNumber("1").GetPosition().y:
            return
set_pad1("C7", 113.5, 70.5, 0)       # A: 100u、+ 113.5、GND 115.5
set_pad1("C14", 118.8, 80.48, 0)    # A: 0.1u、Q1 と Q2 のあいだ (+12V 118.8、ISENSE 123.8)
set_pad1("C13", 186.5, 70.5, 180)    # B: 100u、+ 186.5、GND 184.5 (C7 の鏡うつし)
set_pad1("C8", 181.2, 80.48, 180)    # B: 0.1u、Q4 と Q3 のあいだ (+12V 181.2、ISENSE 176.2)
# --- ゲートまわりを詰める ---
# ゲート抵抗と R_gs を、立てて付ける抵抗にして、MOSFET の足のすぐ下に置く
RLIB = "/usr/share/kicad/footprints/Resistor_THT.pretty"
RV = "R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical"
def to_vertical_r(ref):
    old = fp(ref)
    if old.GetFPID().GetLibItemName().wx_str() == RV:
        return
    new = pcbnew.FootprintLoad(RLIB, RV)
    new.SetFPID(pcbnew.LIB_ID("Resistor_THT", RV))
    new.SetReference(ref); new.SetValue(old.GetValue())
    new.SetPath(old.GetPath()); new.SetSheetname(old.GetSheetname()); new.SetSheetfile(old.GetSheetfile())
    for n in ("1", "2"):
        new.FindPadByNumber(n).SetNet(old.FindPadByNumber(n).GetNet())
    b.Delete(old); b.Add(new); FPS[ref] = new
def place_r(ref, x, y_top, top_pad):   # 縦に立て、top_pad の番号のパッドを上 (y_top) にする
    other = "1" if top_pad == "2" else "2"
    for rot in (90, 270):
        f = fp(ref)
        f.SetOrientationDegrees(rot)
        d = f.FindPadByNumber(top_pad).GetPosition() - f.GetPosition()
        f.SetPosition(V(x, y_top) - d)
        if f.FindPadByNumber(other).GetPosition().y > f.FindPadByNumber(top_pad).GetPosition().y:
            return
YR = 85.0
for ref, x, top in [("R1", 111.71, "2"), ("R3", 116.29, "2"), ("R2", 130.98, "2"), ("R4", 126.4, "1"),
                    ("R7", 188.29, "2"), ("R9", 183.71, "2"), ("R8", 169.02, "2"), ("R10", 173.6, "1")]:
    to_vertical_r(ref)
    place_r(ref, x, YR, top)
# IRS2003 と、そのまわりの部品を、空いた分だけ上へ動かす
def move(ref, dy):
    f = fp(ref); p = f.GetPosition(); f.SetPosition(pcbnew.VECTOR2I(p.x, p.y + mm(dy)))
for ref in ("U2", "C1", "C3", "C4", "D1", "R5", "R6", "U3", "C2", "C5", "C6", "D2", "R11", "R12"):
    move(ref, -10.0)
# GND のテストポイントを、上へ動かしたコンデンサとぶつからない位置へ
fp("TP1").SetPosition(V(138, 100)); fp("TP2").SetPosition(V(162, 100))
# TP6 を少し下げる (ISENSE の線を R17 の下に通すため)
f = fp("TP6"); f.SetPosition(V(150, 89))
# TP4、TP5 (VS) は、Q のあいだに C14、C8 を置くので、VS の線の上へ
fp("TP4").SetPosition(V(121, 73.5)); fp("TP5").SetPosition(V(179, 73.5))
# J2 のピンを入れ替える (左が VS_A、右が VS_B。モーターの線が交差しないように)
j2 = {n: fp("J2").FindPadByNumber(n) for n in ("1", "2")}
j2["1"].SetNet(net("/VS_B")); j2["2"].SetNet(net("/VS_A"))

# 前の線を消す
for t in list(b.GetTracks()):
    b.Delete(t)

# --- Power の線 (表、1.5mm) ---
def T(netname, pts, w=1.5, layer=pcbnew.F_Cu):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(x1, y1)); t.SetEnd(V(x2, y2))
        t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(net(netname))
        b.Add(t)

Y12 = 63.5   # +12V を通す高さ (J1、J2 のパッドの上)
# +12V: J1 → 上へ → 左 (C7 → Q1 のドレイン) と、右 (C8 → Q3 のドレイン)
T("+12V", [(140.58, 67.5), (140.58, Y12)])
T("+12V", [(140.58, Y12), (113.5, Y12), (113.5, 70.5), (113.5, 77.5), (114.0, 78.0), (114.0, 80.48)])
# ハイ側のドレイン → C14、C8 の +12V の足 (ハイ側のソースの足の下をくぐる)
T("+12V", [(114.0, 80.48), (114.0, 82.5), (118.8, 82.5), (118.8, 80.48)])
T("+12V", [(186.0, 80.48), (186.0, 82.5), (181.2, 82.5), (181.2, 80.48)])
T("+12V", [(140.58, Y12), (186.5, Y12), (186.5, 70.5), (186.5, 77.5), (186.0, 78.0), (186.0, 80.48)])
# VS_A: J2 の左 → 左下へ → Q2 のドレイン、Q1 のソース (Q の上でつなぐ)、TP4
T("/VS_A", [(158.0, 67.5), (154.0, 71.5), (133.0, 71.5), (128.69, 75.81), (128.69, 80.48)])
T("/VS_A", [(128.69, 76.5), (116.29, 76.5), (116.29, 80.48)])
T("/VS_A", [(121.0, 73.5), (121.0, 76.5)])
# VS_B: J2 の右 → 右下へ → Q4 のドレイン、Q3 のソース、TP5
T("/VS_B", [(163.08, 67.5), (167.08, 71.5), (171.31, 75.73), (171.31, 80.48)])
T("/VS_B", [(171.31, 76.5), (183.71, 76.5), (183.71, 80.48)])
T("/VS_B", [(179.0, 73.5), (179.0, 76.5)])
# ISENSE: C14 → Q2 のソース → 下をくぐって R17、C8 → Q4 のソース → 下をくぐって R17
T("/ISENSE", [(123.8, 80.48), (126.4, 80.48)])
T("/ISENSE", [(126.4, 80.48), (126.4, 82.5), (141.0, 82.5), (142.38, 81.12), (142.38, 80.0)])
T("/ISENSE", [(176.2, 80.48), (173.6, 80.48)])
T("/ISENSE", [(173.6, 80.48), (173.6, 82.5), (143.76, 82.5), (142.38, 81.12)])
# ケルビン接続: R17 の ISENSE の足から、裏の細い線で TP6 へ (表は太い線で囲まれているため)
T("/ISENSE", [(142.38, 80.0), (142.38, 84.0), (147.38, 89.0), (150.0, 89.0)], w=0.4, layer=pcbnew.B_Cu)

# --- 裏を GND のベタにする ---
z = pcbnew.ZONE(b)
z.SetLayer(pcbnew.B_Cu); z.SetNet(net("GND"))
z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25))
z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
o = z.Outline(); o.NewOutline()
for x, y in [(100.5, 60.5), (199.5, 60.5), (199.5, 139.5), (100.5, 139.5)]:
    o.Append(mm(x), mm(y))
b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(F)
print("ok tracks", len(b.GetTracks()))
