# v2 の基板に、部品とシルクを並べる (配線はしない)。kicad-cli のコンテナの中の Python (pcbnew) で動かす
# 使い方: python3 h-bridge-v2/tools/make_board.py <ネットリスト> <出力.kicad_pcb>
# 座標は、基板の左上を (0, 0) とした mm。部品は外形 (コートヤード) の中心で置く
import re, sys
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm, ToMM

OX, OY, W, H = 100.0, 60.0, 65.0, 55.0
LIB = "/usr/share/kicad/footprints/"
DX = 34.8                       # B のドライバまわりは、A をこの分だけ右へずらした同じ形

A = {                           # ハーフブリッジ (A の部品番号: x, y, 角度)
    "Q1": (10.7, 16.46, 0), "Q2": (19.5, 16.7, 180), "C14": (14.2, 19.6, 0),
    "R1": (7.6, 20.6, 90), "R3": (10.6, 21.8, 0), "R2": (22.3, 20.6, 90), "R4": (19.4, 21.8, 180),
    "U2": (14.6, 28.7, 90), "C1": (9.6, 26.9, 90), "D1": (6.0, 30.0, 90),
    "C4": (9.8, 31.9, 90), "C3": (9.4, 35.6, 0), "R5": (14.0, 35.4, 90), "R6": (16.8, 35.4, 90),
    "C7": (13.7, 5.6, 0), "TP4": (16.0, 11.9, 0),
    "TP7": (11.6, 24.0, 0), "TP9": (5.0, 20.8, 0), "TP8": (17.6, 24.0, 0), "TP10": (24.6, 21.9, 0),
    "TP13": (6.0, 24.6, 0), "TP11": (20.0, 34.0, 0), "TP12": (20.0, 36.4, 0),
}
TO_B = {"Q1": "Q3", "Q2": "Q4", "C14": "C8", "R1": "R7", "R3": "R9", "R2": "R8", "R4": "R10", "U2": "U3",
        "C1": "C2", "D1": "D2", "C4": "C6", "C3": "C5", "R5": "R11", "R6": "R12", "C7": "C13", "TP4": "TP5",
        "TP7": "TP14", "TP9": "TP16", "TP8": "TP15", "TP10": "TP17", "TP13": "TP20", "TP11": "TP18", "TP12": "TP19"}
P = dict(A)
P.update({b: (A[a][0] + DX, A[a][1], A[a][2]) for a, b in TO_B.items()})
# B の MOSFET まわりは、A の鏡うつし (+12V を外側、モーターの線を内側に通し、太い線を交差させない)
for a in ("Q1", "Q2", "C14", "R1", "R2", "R3", "R4", "C7", "TP4", "TP9", "TP10"):
    x, y, r = A[a]
    P[TO_B[a]] = (W - x, y, r if a in ("R1", "R2") else 180 - r)
P["Q3"] = (54.3, 16.7, 180); P["Q4"] = (45.5, 16.46, 0)      # 4 個の足の高さをそろえる
P["TP17"] = (39.6, 21.6, 0)
P.update({
    "H1": (5, 5, 0), "H2": (60, 5, 0), "H3": (5, 50, 0), "H4": (60, 50, 0),
    "J1": (24.5, 5.8, 180), "J2": (40.5, 5.8, 180), "R17": (32.5, 17.0, 0),
    "TP1": (3.4, 11.6, 0), "TP2": (61.6, 11.6, 0), "TP3": (32.5, 38.2, 0),
    "U1": (32.5, 28.9, 0), "C9": (32.5, 22.9, 0),
    "R14": (26.6, 36.4, 0), "D3": (26.6, 38.8, 0),
    "R15": (8.75, 11.0, 270), "D4": (6.95, 11.0, 90),
    "JP2": (32.5, 17.0, 0),        # 裏面。R17 の真下 (1 番を、R17 の 1 番の側に向ける)
    "SW1": (14.6, 42.4, 90), "J3": (14.2, 52.6, 90), "D5": (24.4, 42.4, 0), "R16": (24.4, 45.0, 0),
    "J5": (30.4, 52.6, 90), "R13": (31.0, 45.0, 0), "J7": (43.4, 52.6, 90), "R18": (38.9, 41.8, 0), "C12": (40.4, 45.9, 180),
    "JP1": (51.4, 52.6, 90), "U4": (50.6, 42.6, 0), "C10": (57.0, 42.2, 90), "C11": (45.6, 42.2, 90),
    "TP6": (36.8, 22.9, 0), "TP21": (28.0, 22.9, 0),
})

BACK = {"JP2"}

# ---- ネットリストを読む
net = open(sys.argv[1]).read()
def sexp(s):
    stack, cur = [], []
    for t in re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', s):
        if t == "(": stack.append(cur); cur = []
        elif t == ")": x = cur; cur = stack.pop(); cur.append(x)
        else: cur.append(t[1:-1].replace('\\"', '"') if t[0] == '"' else t)
    return cur[0]
def get(x, k): return next((e for e in x if isinstance(e, list) and e[0] == k), None)
root = sexp(net)
b = pcbnew.CreateEmptyBoard()
nets = {}
pin_net = {}
for n in get(root, "nets")[1:]:
    name = get(n, "name")[1]
    ni = pcbnew.NETINFO_ITEM(b, name); b.Add(ni); nets[name] = ni
    for nd in n:
        if isinstance(nd, list) and nd[0] == "node":
            pin_net[(get(nd, "ref")[1], get(nd, "pin")[1])] = ni

V = lambda x, y: VECTOR2I(mm(OX + x), mm(OY + y))
fps = {}
for c in get(root, "components")[1:]:
    ref, val, fpn = get(c, "ref")[1], get(c, "value")[1], get(c, "footprint")[1]
    lib, name = fpn.split(":")
    path = "/work/h-bridge-v2/h-bridge.pretty" if lib == "h-bridge" else LIB + lib + ".pretty"
    fp = pcbnew.FootprintLoad(path, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetReference(ref); fp.SetValue(val)
    ts = get(c, "tstamps")[1:]
    fp.SetPath(pcbnew.KIID_PATH("/" + ts[0]))
    fp.SetSheetname("/"); fp.SetSheetfile("h-bridge-v2.kicad_sch")
    for f in (get(c, "fields") or [])[1:]:
        if get(f, "name")[1] == "LCSC" and len(f) > 2:
            fp.SetField("LCSC", f[2]); fp.GetField("LCSC").SetVisible(False)
    for k in ("Datasheet", "Description"):
        e = get(c, k.lower()); fp.GetField(k).SetText(e[1] if e and len(e) > 1 else "")
    props = [get(p, "name")[1] for p in c if isinstance(p, list) and p[0] == "property"]
    fp.SetExcludedFromBOM("exclude_from_bom" in props)
    b.Add(fp)
    for p in fp.Pads():
        k = (ref, p.GetNumber())
        if k in pin_net: p.SetNet(pin_net[k])
    x, y, rot = P[ref]
    if ref in BACK: fp.Flip(VECTOR2I(0, 0), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot); fp.SetPosition(VECTOR2I(0, 0))
    cen = fp.GetCourtyard(pcbnew.B_CrtYd if ref in BACK else pcbnew.F_CrtYd).BBox().GetCenter()
    fp.SetPosition(V(x, y) - cen)
    fps[ref] = fp
print("not in netlist:", sorted(set(P) - set(fps)))

r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
r.SetLayer(pcbnew.Edge_Cuts); r.SetWidth(mm(0.1)); r.SetStart(V(0, 0)); r.SetEnd(V(W, H)); b.Add(r)

# ---- シルク
def style(t, size, bold=False):
    t.SetTextSize(VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(size * .15 if size > 1.2 else 0.18 if bold else 0.15 if size >= 1 else 0.13))
def text(s, x, y, size=1.0, rot=0, layer=pcbnew.F_SilkS, bold=False, left=False):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(layer); t.SetPosition(V(x, y)); style(t, size, bold)
    t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    if left: t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t)
exec(open("h-bridge-v2/tools/silk.py").read())
b.Save(sys.argv[2])
