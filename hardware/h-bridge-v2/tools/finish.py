# Freerouting の結果を読み込み、表の GND のベタと、表と裏をつなぐビアを足す
# 使い方: python3 h-bridge-v2/tools/finish.py <基板> <.ses>
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.FromMM
assert pcbnew.ImportSpecctraSES(b, sys.argv[2])
gnd = b.FindNet("GND")
z = pcbnew.ZONE(b); z.SetLayer(pcbnew.F_Cu); z.SetNet(gnd)
z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.5))
o = z.Outline(); o.NewOutline()
for x, y in ((0.5, 0.5), (64.5, 0.5), (64.5, 54.5), (0.5, 54.5)): o.Append(mm(100 + x), mm(60 + y))
b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
# 表と裏の GND をつなぐビア: 5mm おきに、両面ともベタの中にある所だけ
import math
Z = [q for q in b.Zones() if not q.GetIsRuleArea()]
pads = [p for p in b.GetPads()]
def ok(x, y):
    for i in range(16):
        q = pcbnew.VECTOR2I(mm(x + 0.75 * math.cos(i * math.pi / 8)), mm(y + 0.75 * math.sin(i * math.pi / 8)))
        if not all(k.HitTestFilledArea(k.GetFirstLayer(), q) for k in Z): return False
        if any(p.HitTest(q) for p in pads): return False
    if any(math.hypot(x - 100 - hx, y - 60 - hy) < 4.2 for hx in (5, 60) for hy in (5, 50)): return False
    return True
# シルクの文字に重ならないように置く。まず表も裏も避け、ビアが 2 個に足りない島だけ、裏の文字は許す
def texts(layer):
    t = [d for d in b.GetDrawings() if d.GetLayer() == layer and isinstance(d, pcbnew.PCB_TEXT)]
    return t + [f.Reference() for f in b.GetFootprints() if f.Reference().IsVisible() and f.Reference().GetLayer() == layer]
def on_text(x, y, layer):
    r = pcbnew.VECTOR2I(mm(x), mm(y))
    return any(t.GetBoundingBox().GetInflated(mm(0.45)).Contains(r) for t in TXT[layer])
TXT = {l: texts(l) for l in (pcbnew.F_SilkS, pcbnew.B_SilkS)}
def gnd_vias():
    return [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
front = next(k for k in Z if k.GetFirstLayer() == pcbnew.F_Cu)
isl = pcbnew.SHAPE_POLY_SET(front.GetFilledPolysList(pcbnew.F_Cu))
def put(x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y))); v.SetWidth(mm(0.7)); v.SetDrill(mm(0.35)); v.SetNet(gnd); b.Add(v)
grid = [(100 + 0.5 * i, 60 + 0.5 * j) for i in range(3, 128) for j in range(3, 108)]
free = [(x, y) for x, y in grid if not on_text(x, y, pcbnew.F_SilkS) and ok(x, y)]
dist = lambda x, y: min(math.hypot(pcbnew.ToMM(p.x) - x, pcbnew.ToMM(p.y) - y) for p in gnd_vias())
n = 0
for x, y in free:
    if not on_text(x, y, pcbnew.B_SilkS) and dist(x, y) > 4.5: put(x, y); n += 1
for k in range(isl.OutlineCount()):
    o = isl.Outline(k)
    mine = [q for q in free if o.PointInside(pcbnew.VECTOR2I(mm(q[0]), mm(q[1])))]
    while sum(o.PointInside(p) for p in gnd_vias()) < 2:
        c = [q for q in mine if dist(*q) > 1.5]
        if not c: break
        c.sort(key=lambda q: (on_text(*q, pcbnew.B_SilkS), -dist(*q))); put(*c[0]); n += 1
print("stitching vias:", n)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(sys.argv[1])
for t in b.GetTracks():     # 文字に重なるビアが残っていないか
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition()
        for q in TXT[pcbnew.F_SilkS]:
            if q.GetBoundingBox().GetInflated(mm(0.3)).Contains(p):
                print("via on text:", q.GetShownText(True), t.GetNetname(), round(pcbnew.ToMM(p.x) - 100, 2), round(pcbnew.ToMM(p.y) - 60, 2))
