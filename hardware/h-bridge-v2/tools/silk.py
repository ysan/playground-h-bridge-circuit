# v2 のシルク (make_board.py から読み込む)。文字は英数字だけ
F8 = 0.8
# 番号の置き場所: 部品の中心からの (dx, dy, 角度)。書いていない小さい部品は、寝ていれば上、立っていれば左
REF = {
    "R3": (-1.0, 1.2, 0), "R9": (0, -1.35, 0), "R10": (0.8, -1.2, 0), "R4": (0, -1.35, 0), "C14": (-3.9, 0, 0), "C8": (-3.0, 0, 0), "R2": (0, 2.2, 0), "R1": (0, 2.2, 0),
    "C1": (0, -2.2, 0), "C2": (-1.25, 0, 90), "R12": (0, 2.65, 0), "D1": (-2.4, 0, 90), "C4": (0, 2.05, 0), "C3": (0, 1.8, 0), "R5": (0, 2.1, 0), "R6": (0, 2.7, 0),
    "C9": (0, -1.35, 0), "D5": (-1.9, -2.35, 0), "SW1": (-6.4, 0, 90), "R14": (0, -1.35, 0), "D3": (-2.6, 0, 0), "D4": (-0.5, 2.3, 0), "R15": (-0.1, 2.3, 0),
    "C10": (0, 2.4, 0), "C11": (0, 2.2, 0), "R13": (0, -1.35, 0), "R16": (0, 1.35, 0),
}
BIG = {}   # 番号と値を一緒に書く部品: (文字、x、y、角度)
for a in "AB":
    q1, q2, u, c = ("Q1", "Q2", "U2", "C7") if a == "A" else ("Q3", "Q4", "U3", "C13")
    BIG[q1] = (q1, P[q1][0], 13.3, 0); BIG[q2] = (q2, P[q2][0], 13.3, 0)
    BIG[u] = (u + " IRS2007S", P[u][0] + 4.1, 28.9 if a == "A" else 29.4, 90)
    BIG[c] = (c + " >=25V", P[c][0], 0.85, 0)
BIG["U1"] = ("U1 ATtiny1604", 33.4, 34.5, 0)
BIG["U4"] = ("U4 78L05", 50.6, 39.2, 0)
BIG["R17"] = ("R17 0.1R >=2W", 32.5, 13.6, 0)
BIG["R18"] = ("R18 1k", 38.9, 39.75, 0); BIG["C12"] = ("C12", 35.4, 45.9, 0)
BIG["D3"] = ("LED D3", 22.5, 38.6, 0)
BIG["J1"] = ("J1", 31.4, 11.0, 0); BIG["J2"] = ("J2", 33.7, 11.0, 0)
BIG["J3"] = ("J3", 7.6, 54.0, 0)
BIG["J5"] = ("J5", 21.1, 52.6, 0); BIG["J7"] = ("J7", 39.4, 52.6, 0); BIG["JP1"] = ("JP1 5V FROM", 51.4, 47.6, 0)

for ref, fp in fps.items():
    fp.Value().SetVisible(False)
    t = fp.Reference(); style(t, F8)
    x, y, rot = P[ref]
    if ref == "JP2":
        t.SetVisible(False); continue
    if re.match(r"(H|TP)\d", ref) or ref in BIG:
        t.SetVisible(False)
        if ref in BIG: text(*BIG[ref][:3], F8, BIG[ref][3])
        continue
    base = ref if ref in REF else next((a for a, bb in TO_B.items() if bb == ref), ref)
    dx, dy, a = REF.get(base, (0, -1.35, 0) if rot in (0, 180) else (-1.35, 0, 90))
    t.SetPosition(V(x + dx, y + dy)); t.SetKeepUpright(False); t.SetTextAngleDegrees(a)

def pad(ref, n):
    p = next(p for p in fps[ref].Pads() if p.GetNumber() == str(n)).GetPosition()
    return ToMM(p.x) - OX, ToMM(p.y) - OY

# MOSFET の足の名前 (型番は書かない。別の型に替えることがあるので)
for q in ("Q1", "Q2", "Q3", "Q4"):
    for n, s in ((1, "G"), (2, "D"), (3, "S")): text(s, pad(q, n)[0], 14.6, F8)

# コネクタのピンの名前
def pins(ref, names, y1, y2):
    for i, s in enumerate(names, 1):
        x, _ = pad(ref, i)
        l = s.split("|")
        if len(l) == 2: text(l[0], x, y1, F8)
        text(l[-1], x, y2, F8)
pins("J3", ["5V|IN", "GND", "FT|RX", "FT|TX"], 48.7, 49.9)
pins("J5", ["PA1", "PA3", "PA6", "PA7", "5V|OUT", "GND"], 48.7, 49.9)
pins("J7", ["ISNS|OUT", "GND"], 48.7, 49.9)
pins("JP1", ["USB", "", "REG"], 48.7, 49.3)
text("12V IN", pad("J1", 1)[0] + 0.5, 12.5, F8 + .1, bold=True); text("GND", pad("J1", 2)[0] + 0.6, 12.5, F8 + .1, bold=True)
text("A", pad("J2", 2)[0], 12.2, 0.9, bold=True); text("B", pad("J2", 1)[0], 12.2, 0.9, bold=True); text("MOTOR", 40.5, 13.2, F8)
text("UPDI", 11.4, 46.9, F8, bold=True); text("UART", 17.8, 46.9, F8, bold=True)
text("RUN", 29.6, 39.5, F8); text("12V", 7.85, 8.95, F8)

# 測る場所の名前
for a, dx in (("A", 0), ("B", DX)):
    m = dict(zip(TO_B, TO_B)) if a == "A" else TO_B
    text("VS_" + a, 19.1 if a == "A" else 45.9, 11.7, F8)
    for tp, s, ox, oy in (("TP7", "HO", 1.9, 0), ("TP8", "LO", 1.8, 0.2), ("TP9", "GH", 0, -1.4), ("TP10", "GL", 0, 1.7),
                          ("TP13", "VB", 0, -1.4), ("TP11", "HIN", 2.4, 0), ("TP12", "/LIN", 2.6, 0)):
        x, y, _ = P[m[tp]]
        if m[tp] == "TP17": oy = -1.4
        if m[tp] == "TP15": oy = -0.15
        text(s, x + ox, y + oy, F8)
    text(a, 2.4 + (0 if a == "A" else 60.2), 28 if a == "A" else 28, 2.0, bold=True)
for tp in ("TP1", "TP2"): text("GND", P[tp][0], P[tp][1] + 2.6, F8)
text("GND", 35.8, 38.2, F8); text("ISENSE", 36.4, 21.2, F8); text("+5V", 28.0, 21.4, F8)
text("H-BRIDGE v2", 32.5, 5.4, 0.9, 90, bold=True)

# 裏: 値の一覧と使い方 (x は、裏から見て左端からの距離)
def back(s, x, y, size=1.0, bold=False): text(s, W - x, y, size, 0, pcbnew.B_SilkS, bold, left=True)
back("H-BRIDGE v2   2027-01", 5, 21.5, 1.5, True)
text("JP2: CUT when R17 is fitted", 32.5, 19.1, 1.0, 0, pcbnew.B_SilkS, True)
T1 = ["R1 R2 R7 R8 : 47", "R3 R9 R13 : 100k", "R4 R5 R6 R10 R11 R12 R15 : 10k", "R14 R16 : 470   R18 : 1k", "R17 : 0.1 (2W or more)",
      "C1 C2 C10 : 1u 50V", "C3 C5 : 10u 50V", "C7 C13 : 100u (25V or more)", "other C : 0.1u 50V", "D1 D2 D5 : SS34", "D3 green  D4 blue"]
T2 = ["POWER", "JP1=USB: 5V first, then 12V", "JP1=REG: 12V first, then USB", "J3 5V is INPUT", "J5 5V is OUTPUT only", "  (REG: 100mA max total)",
      "", "SW1", "UPDI: write   UART: run", "J3 RX/TX: USB-serial side"]
for i, s in enumerate(T1): back(s, 5, 24.4 + 1.65 * i)
for i, s in enumerate(T2):
    if s: back(s, 35, 24.4 + 1.65 * i, bold=s in ("POWER", "SW1"))
