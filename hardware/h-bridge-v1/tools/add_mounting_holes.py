# 基板に取り付け穴 H1〜H4 (M3、穴 3.2mm) を足し、ぶつかる部品 (J3、C10) をずらす (コンテナの中で動かす)
#   使い方: python3 add_mounting_holes.py <基板> <回路図>
# 穴は四隅から 5mm 内側で、間隔は 90 x 70mm。タミヤのユニバーサルプレート (3mm の穴、5mm 間隔) に合う
# 穴のまわり (半径 3.5mm、ネジの頭が当たる範囲) は、線、ビア、ベタを禁止する
# ずらした部品の線と、禁止の範囲にかかる線は消すので、このあと自動配線で引き直す
import math, re, sys
import pcbnew

board_path, sch_path = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(board_path)
FPS = {f.GetReference(): f for f in b.GetFootprints()}
if "H1" in FPS:
    sys.exit("already added")

HOLES = {"H1": (105.0, 65.0), "H2": (195.0, 65.0), "H3": (105.0, 135.0), "H4": (195.0, 135.0)}
KEEP_R = 3.5
MOVE = {"J3": (0.0, -5.0), "C10": (1.5, -13.0)}   # ずらす量 (mm)

mm = pcbnew.FromMM
to_mm = pcbnew.ToMM


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


# 回路図の H1〜H4 の uuid (基板の部品と結びつける)
sch = open(sch_path).read()
uuids = {}
for m in re.finditer(r'\(lib_id "Mechanical:MountingHole"\).*?\(uuid "([^"]+)"\).*?\(property "Reference" "(H\d)"', sch, re.S):
    uuids[m.group(2)] = m.group(1)

# 1. 穴を足す
for ref, (x, y) in HOLES.items():
    fp = pcbnew.FootprintLoad("/usr/share/kicad/footprints/MountingHole.pretty", "MountingHole_3.2mm_M3")
    fp.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    fp.SetReference(ref)
    fp.SetValue("M3")
    fp.SetField("Description", "Mounting Hole without connection")   # 回路図の記号と合わせる
    fp.SetPosition(pt(x, y))
    fp.SetPath(pcbnew.KIID_PATH("/" + uuids[ref]))
    fp.SetSheetname("/")
    fp.SetSheetfile("h-bridge-v1.kicad_sch")
    fp.Reference().SetVisible(False)
    b.Add(fp)

# 2. 穴のまわりを、線、ビア、ベタの禁止にする (表と裏)
for ref, (x, y) in HOLES.items():
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(True)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    z.SetZoneName(f"keepout_{ref}")
    o = z.Outline()
    o.NewOutline()
    for k in range(32):
        a = 2 * math.pi * k / 32
        o.Append(mm(x + KEEP_R * math.cos(a)), mm(y + KEEP_R * math.sin(a)))
    b.Add(z)

# 3. 部品をずらす。もとのパッドにつながっていた線の端を覚えておく
old_pads = []
for ref, (dx, dy) in MOVE.items():
    fp = FPS[ref]
    for p in fp.Pads():
        old_pads.append((p.GetPosition(), p.GetNetCode()))
    fp.Move(pt(dx, dy) - pt(0, 0))
new_pads = [p for ref in MOVE for p in FPS[ref].Pads()]


def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    L = vx * vx + vy * vy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L))
    return math.hypot(ax + t * vx - px, ay + t * vy - py)


def near(t, x, y, r):
    s, e = t.GetStart(), t.GetEnd()
    return seg_dist(x, y, to_mm(s.x), to_mm(s.y), to_mm(e.x), to_mm(e.y)) < r + to_mm(t.GetWidth()) / 2


# 4. 消す線: 穴のまわりにかかる線、もとのパッドにつながっていた線、ずらした先のパッドにかかる線
dead = {}   # 線の id -> 線 (swig の線は set に入れられないので)
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        if any(math.hypot(to_mm(p.x) - x, to_mm(p.y) - y) < KEEP_R + 0.6 for x, y in HOLES.values()):
            dead[t.m_Uuid.AsString()] = t
        continue
    if any(near(t, x, y, KEEP_R) for x, y in HOLES.values()):
        dead[t.m_Uuid.AsString()] = t
    for pos, net in old_pads:
        if net == t.GetNetCode() and (t.GetStart() == pos or t.GetEnd() == pos):
            dead[t.m_Uuid.AsString()] = t
    for p in new_pads:
        q = p.GetPosition()
        if p.GetNetCode() != t.GetNetCode() and near(t, to_mm(q.x), to_mm(q.y), 1.5):
            dead[t.m_Uuid.AsString()] = t
for t in dead.values():
    b.Delete(t)

# 5. 端がどこにもつながらなくなった線を、なくなるまで消す
while True:
    ends = {}
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            ends.setdefault((t.GetPosition().x, t.GetPosition().y), []).append(t)
        else:
            for q in (t.GetStart(), t.GetEnd()):
                ends.setdefault((q.x, q.y), []).append(t)
    pads = [p for f in b.GetFootprints() for p in f.Pads()]
    gone = {}
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            continue
        for q in (t.GetStart(), t.GetEnd()):
            if len(ends[(q.x, q.y)]) > 1:
                continue
            if any(p.GetNetCode() == t.GetNetCode() and p.HitTest(q) for p in pads):
                continue
            gone[t.m_Uuid.AsString()] = t
            break
    if not gone:
        break
    for t in gone.values():
        b.Delete(t)

b.Save(board_path)
print("holes added, removed tracks:", len(dead))
