# v2 の太い線 (+12V、モーター、ISENSE) を引く。KiCad のコンテナの中で動かす
# 使い方: python3 h-bridge-v2/tools/route_power.py <基板>
# 座標は、基板の左上を (0, 0) とした mm。B は A の鏡うつし (x → 65 - x)
import sys, pcbnew
F = sys.argv[1]
b = pcbnew.LoadBoard(F)
mm = pcbnew.FromMM
V = lambda x, y: pcbnew.VECTOR2I(mm(100 + x), mm(60 + y))
def T(net, w, pts, layer=pcbnew.F_Cu):
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(*p)); t.SetEnd(V(*q)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(b.FindNet(net)); b.Add(t)
M = lambda pts: [(65 - x, y) for x, y in pts]
def pad(r, n):
    p = b.FindFootprintByReference(r).FindPadByNumber(n).GetPosition()
    return pcbnew.ToMM(p.x) - 100, pcbnew.ToMM(p.y) - 60

# +12V: J1 から上の端を通って左右へ、C7・C13 を通ってハイ側のドレインへ
j1, c7 = pad("J1", "1"), pad("C7", "1")
T("+12V", 2.4, [j1, (j1[0], 2.3)])
T("+12V", 2.4, [(c7[0], 2.3), (65 - c7[0], 2.3)])
q1, q2 = pad("Q1", "2"), pad("Q2", "2")
d = [(c7[0], 2.3), c7, (c7[0], 11.6), (q1[0], 13.4)]
d2 = [(q1[0], 13.4), q1]
d3 = [q1, (q1[0], 18.2), (q1[0] + 0.5, 18.7), (13.0, 18.7), pad("C14", "1")]
for f in (lambda p: p, M):
    T("+12V", 2.2, f(d)); T("+12V", 1.7, f(d2)); T("+12V", 1.1, f(d3))
# モーター: J2 からロー側のドレインと、ハイ側のソースへ
s1 = pad("Q1", "3")
va = [(20.5, 9.8), (q2[0], 10.8), (q2[0], 13.6)]
T("/VS_A", 3.0, [pad("J2", "2"), (37.96, 7.6), (35.76, 9.8)] + va)
T("/VS_B", 3.0, [pad("J2", "1"), (43.04, 8.2), (65 - q2[0], 10.7), (65 - q2[0], 13.6)])
for n, f in (("/VS_A", lambda p: p), ("/VS_B", M)):
    T(n, 1.7, f([(q2[0], 13.6), q2]))
    T(n, 2.2, f([(q2[0], 12.2), pad("TP4", "1"), (14.6, 13.6)])); T(n, 1.7, f([(14.6, 13.6), (s1[0], 15.2), s1]))
# ISENSE: 両方のロー側のソースと C14・C8 から R17 へ (表だけを通す)
s2, r1, r2 = pad("Q2", "3"), pad("R17", "1"), pad("R17", "2")
T("/ISENSE", 1.1, [pad("C14", "2"), (s2[0] - 0.6, 18.35), (s2[0], 18.35)])
T("/ISENSE", 1.3, [s2, (s2[0], 18.35), (23.4, 18.35), r1])
T("/ISENSE", 1.1, [pad("C8", "2"), (65 - s2[0] + 0.6, 18.35), (65 - s2[0], 18.35)])
T("/ISENSE", 1.3, [pad("Q4", "3"), (65 - s2[0], 18.35), (41.7, 18.35), (40.9, 19.15), (37.6, 19.15), (36.0, 17.5)])
T("/ISENSE", 3.0, [r1, (35.5, 17.0)])
# 電流検出の細い線は、R17 の足から直接取る (太い線の途中から取ると、線の抵抗の分だけずれる)
tp6, r18 = pad("TP6", "1"), pad("R18", "1")
T("/ISENSE", 0.3, [r1, (r1[0], 19.2), (r1[0] + 1.0, 20.2), (tp6[0] - 2.7, 20.2), tp6])
T("/ISENSE", 0.3, [tp6, (37.4, tp6[1] + 0.6), (37.4, r18[1] - 3.4), (r18[0], r18[1] - 1.2), r18])
# はんだジャンパ JP2 (裏): R17 の足から
T("/ISENSE", 2.0, [r1, (30.9, 17.0)], pcbnew.B_Cu); T("/ISENSE", 1.4, [(30.9, 17.0), (31.65, 17.0)], pcbnew.B_Cu)
T("GND", 2.0, [r2, (34.1, 17.0)], pcbnew.B_Cu); T("GND", 1.4, [(34.1, 17.0), (33.35, 17.0)], pcbnew.B_Cu)

# 配線禁止: ネジの頭 (M3、直径 6mm に余裕を足す) と、上の端 (+12V の外側)
import math
def keepout(pts):
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True)
    z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for x, y in pts: o.Append(mm(100 + x), mm(60 + y))
    b.Add(z)
for x, y in ((5, 5), (60, 5), (5, 50), (60, 50)):
    keepout([(x + 3.5 * math.cos(i * math.pi / 12), y + 3.5 * math.sin(i * math.pi / 12)) for i in range(24)])
keepout([(9, 0.3), (56, 0.3), (56, 1.0), (9, 1.0)])
for x1, y1, x2, y2 in ((0, 54.3, 65, 55), (0, 0, 0.7, 55), (64.3, 0, 65, 55)):   # 基板の端
    keepout([(x1, y1), (x2, y1), (x2, y2), (x1, y2)])

# GND のベタ (裏はほぼ全面、表は空いているところ)
for layer in (pcbnew.B_Cu, pcbnew.F_Cu):
    if layer == pcbnew.F_Cu and "--front" not in sys.argv: continue
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(b.FindNet("GND"))
    z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.8))
    o = z.Outline(); o.NewOutline()
    for x, y in ((0.5, 0.5), (64.5, 0.5), (64.5, 54.5), (0.5, 54.5)): o.Append(mm(100 + x), mm(60 + y))
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(F)
