# v1 の回路図 (h-bridge-v1) から、v2 (h-bridge-v2) の回路図を作る
#   - 抵抗、セラミックコンデンサ、ダイオード、LED を表面実装に替える (電流検出のフィルタ R18、C12 と、レギュレータ U4 は足つきのまま)
#   - ゲートドライバを IRS2007S に替える (足の並びは IRS2003 と同じ)
#   - 測る場所のパッド (TP6〜TP21) を足す
#   - 12V が来ると光る青い LED (D4、R15) を足す
#   - R17 と並列に、初めからつながったはんだジャンパ JP2 を足す (R17 を付けるときに切る)
#   - JLCPCB の部品番号を LCSC の欄に入れる (欄がない部品は、自分で付ける)
# 使い方 (hardware/ で): python3 h-bridge-v2/tools/make_sch.py
# v2 の回路図を GUI で直した後は、上書きになるので使わない
import os, re, shutil, sys, uuid
sys.path.insert(0, "tools")   # 共通の道具 (sch_blocks.py)
from sch_blocks import split, kind, ref, at, pts

SRC, DST = "h-bridge-v1", "h-bridge-v2"
NS = uuid.UUID("5b0d6a0e-6a0c-4c0f-9a55-2d1c7b1e0002")
R = "Resistor_SMD:R_0603_1608Metric"
C6 = "Capacitor_SMD:C_0603_1608Metric"
C8 = "Capacitor_SMD:C_0805_2012Metric"
C12 = "Capacitor_SMD:C_1206_3216Metric"
PAD = "TestPoint:TestPoint_Pad_D1.0mm"

PARTS = {}   # 部品番号: (値、フットプリント、LCSC)
def put(refs, value, fp, lcsc):
    for r in refs.split():
        PARTS[r] = (value, fp, lcsc)
put("R1 R2 R7 R8", "47", R, "C23182")
put("R3 R9 R13", "100k", R, "C25803")
put("R4 R5 R6 R10 R11 R12", "10k", R, "C25804")
put("R14 R16", "470", R, "C23179")
put("R18", "1k", "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal", None)   # 値を替えて試すので、足つき
put("C12", "0.1u", "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm", None)
put("C4 C6 C8 C9 C11 C14", "0.1u 50V", C6, "C14663")
put("C1 C2 C10", "1u 50V", C8, "C28323")
put("C3 C5", "10u 50V", C12, "C13585")
put("D1 D2 D5", "SS34", "Diode_SMD:D_SMA", "C8678")
put("D3", "LED green", "LED_SMD:LED_0603_1608Metric", "C2986059")
put("U1", "ATtiny1604-SS", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", "C614830")
put("U2 U3", "IRS2007S", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "C538240")
put("C7 C13", "100u 25V", "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", None)   # 大きいものに替えられるように 8mm 用
put("U4", "L78L05", "Package_TO_SOT_THT:TO-92_Inline_Wide", None)   # v1 と同じ足つき。足の間隔は 2.54mm に広げる

# 12V の表示灯: D3 のまわりを写して、12V と GND の間に置く (写す元: 新しい番号、値、LCSC)
LAMP = {"R14": ("R15", "10k", "C25804"), "D3": ("D4", "LED blue", "C2986058"), "#PWR004": ("#PWR062", None, None)}
LAMP_WIRES = [[(121.92, 81.28), (124.46, 81.28)], [(132.08, 81.28), (134.62, 81.28)], [(142.24, 81.28), (144.78, 81.28)]]
LAMP_DY = 142.24

PADS = [("TP7", "HO_A"), ("TP8", "LO_A"), ("TP9", "GH_A"), ("TP10", "GL_A"), ("TP11", "HIN_A"),
        ("TP12", "~{LIN}_A"), ("TP13", "VB_A"), ("TP14", "HO_B"), ("TP15", "LO_B"), ("TP16", "GH_B"),
        ("TP17", "GL_B"), ("TP18", "HIN_B"), ("TP19", "~{LIN}_B"), ("TP20", "VB_B"), ("TP21", "+5V")]

TEXT = {
    "H-bridge (03): half-bridge A and B with ATtiny1604": "H-bridge v2: half-bridge A and B with ATtiny1604",
    "Mounting holes: M3, 90 x 70 mm pitch (fits Tamiya universal plate, 5 mm grid)":
        "Mounting holes: M3, 5 mm grid (fits Tamiya universal plate)",
    "R17: shunt for both bridges (THT). Until it is ready, solder a wire in its place.":
        "R17: shunt for both bridges (THT). JP2 (closed) bypasses it: cut JP2 when R17 is fitted.",
}

def setprop(s, name, val):
    return re.sub(r'(\(property "%s" )"[^"]*"' % name, lambda m: '%s"%s"' % (m.group(1), val), s, count=1)

def edit(s, value, fp, lcsc):
    s = setprop(setprop(s, "Value", value), "Footprint", fp)
    s = setprop(s, "Datasheet", "")
    if lcsc:
        x, y = re.search(r"\(at ([-\d.]+) ([-\d.]+)", s).groups()
        prop = ('\t\t(property "LCSC" "%s"\n\t\t\t(at %s %s 0)\n\t\t\t(hide yes)\n\t\t\t(show_name no)\n'
                '\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n'
                '\t\t\t\t)\n\t\t\t)\n\t\t)\n') % (lcsc, x, y)
        i = s.index('\t\t(pin "')
        s = s[:i] + prop + s[i:]
    return s

src = open(f"{SRC}/{SRC}.kicad_sch").read()
head, blocks = split(src)
tpl = {k: None for k in ("TP6", "wire", "label", "5V", "12V")}
out, seen = [], set()
for b in blocks:
    s = "\n".join(b)
    if kind(b) == "symbol":
        r = ref(b)
        if r == "TP6":
            tpl["TP6"] = s
            s = setprop(s, "Footprint", PAD).replace("(in_bom yes)", "(in_bom no)")
        if r == "#PWR053":
            tpl["12V"] = s
        if r == "#PWR006":
            tpl["5V"] = s
        if r in PARTS:
            s = edit(s, *PARTS[r]); seen.add(r)
    if kind(b) == "wire" and "(xy 373.38 53.34)" in s:
        tpl["wire"] = s
    if kind(b) == "label" and at(b) == (373.38, 53.34):
        tpl["label"] = s
    out.append(s)
assert seen == set(PARTS), set(PARTS) - seen
assert all(tpl.values()), tpl

def fresh(s, key):
    n = [0]
    def u(m):
        n[0] += 1
        return '(uuid "%s")' % uuid.uuid5(NS, f"{key}-{n[0]}")
    return re.sub(r'\(uuid "[^"]+"\)', u, s)

def move(s, dx, dy):
    f = lambda v: ("%.4f" % v).rstrip("0").rstrip(".")
    s = re.sub(r"\(at ([-\d.]+) ([-\d.]+)", lambda m: "(at %s %s" % (f(float(m[1]) + dx), f(float(m[2]) + dy)), s)
    return re.sub(r"\(xy ([-\d.]+) ([-\d.]+)\)", lambda m: "(xy %s %s)" % (f(float(m[1]) + dx), f(float(m[2]) + dy)), s)

new = []
for i, (tp, net) in enumerate(PADS):
    dx, dy = -40.64 * (1 - i // 8), 50.8 + 7.62 * (i % 8)
    s = setprop(tpl["TP6"].replace('"TP6"', f'"{tp}"'), "Footprint", PAD).replace("(in_bom yes)", "(in_bom no)")
    new += [fresh(move(s, dx, dy), tp), fresh(move(tpl["wire"], dx, dy), tp + "w")]
    if net == "+5V":     # ラベルではなく電源記号につなぐ
        x, y = at(tpl["5V"].split("\n"))
        new.append(fresh(move(tpl["5V"].replace("#PWR006", "#PWR060"), 373.38 + dx - x, 53.34 + dy - y), tp + "p"))
    else:
        new.append(fresh(move(tpl["label"].replace('"ISENSE"', f'"{net}"'), dx, dy), tp + "l"))
lamp = []
for b in out:
    k, r = kind(b.split("\n")), ref(b.split("\n"))
    if k == "symbol" and r in LAMP:
        name, val, lcsc = LAMP[r]
        s = b.replace(f'"{r}"', f'"{name}"')
        if val:
            s = setprop(setprop(s, "Value", val), "LCSC", lcsc)
        lamp.append(fresh(move(s, 0, LAMP_DY), name))
    if k == "wire" and pts(b.split("\n")) in LAMP_WIRES:
        lamp.append(fresh(move(b, 0, LAMP_DY), "lampw%d" % len(lamp)))
x, y = at(tpl["12V"].split("\n"))
lamp.append(fresh(move(tpl["12V"].replace("#PWR052", "#PWR061").replace("#PWR053", "#PWR061"), 121.92 - x, 81.28 + LAMP_DY - y), "lamp12"))
assert len(lamp) == 7, len(lamp)
new += lamp
# はんだジャンパ JP2 (ISENSE と GND の間)
JX, JY = 101.6, 139.7
sym = open("h-bridge-v2/tools/solder_jumper.txt").read().rstrip("\n").replace('(symbol "SolderJumper_2_Bridged"', '(symbol "Jumper:SolderJumper_2_Bridged"', 1)
sym = "\n".join("\t" + l for l in sym.split("\n"))
i = next(i for i, b in enumerate(blocks) if b[0].startswith("\t(lib_symbols"))
out[i] = out[i][:out[i].rindex("\n\t)")] + "\n" + sym + "\n\t)"
base = next(b for b in out if kind(b.split("\n")) == "symbol" and ref(b.split("\n")) == "R17")
root = re.search(r'\(path "([^"]+)"', base)[1]
EFF = "(effects (font (size 1.27 1.27)))"
def P_(n, v, dy, hide): return '\t\t(property "%s" "%s" (at %s %s 0) %s %s)\n' % (n, v, JX, JY + dy, "(hide yes)" if hide else "", EFF)
new.append(fresh('\t(symbol\n\t\t(lib_id "Jumper:SolderJumper_2_Bridged")\n\t\t(at %s %s 0)\n\t\t(unit 1)\n\t\t(exclude_from_sim no)\n'
    '\t\t(in_bom no)\n\t\t(on_board yes)\n\t\t(dnp no)\n\t\t(uuid "x")\n' % (JX, JY)
    + P_("Reference", "JP2", -5.08, False) + P_("Value", "R17 bypass", -2.54, False)
    + P_("Footprint", "Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm", 0, True)
    + '\t\t(pin "1" (uuid "x"))\n\t\t(pin "2" (uuid "x"))\n\t\t(instances (project "%s" (path "%s" (reference "JP2") (unit 1))))\n\t)' % (SRC, root), "JP2"))
new.append(fresh('\t(label "ISENSE" (at %s %s 180) (effects (font (size 1.27 1.27)) (justify right bottom)) (uuid "x"))' % (JX - 5.08, JY), "JP2l"))
g = next(b for b in out if kind(b.split("\n")) == "symbol" and ref(b.split("\n")) == "#PWR010")
gx, gy = at(g.split("\n"))
new.append(fresh(move(g.replace("#PWR010", "#PWR063"), JX + 5.08 - gx, JY - gy), "JP2g"))
i = next(i for i, b in enumerate(blocks) if kind(b) == "sheet_instances")
out[i:i] = new
t = "\n".join(["\n".join(head)] + out)
for a, b in TEXT.items():
    assert a in t, a
    t = t.replace(a, b)
t = t.replace(f'(project "{SRC}"', f'(project "{DST}"')

os.makedirs(DST, exist_ok=True)
open(f"{DST}/{DST}.kicad_sch", "w").write(t)
pro = open(f"{SRC}/{SRC}.kicad_pro").read().replace(f"{SRC}.kicad", f"{DST}.kicad").replace(f'"name": "{SRC}"', f'"name": "{DST}"')
import json
pro = json.loads(pro)   # 5V の線も Power の太さにする
pro["net_settings"]["netclass_patterns"] += [{"netclass": "Power", "pattern": n} for n in ("+5V", "/5V_USB", "/5V_REG")]
pro = json.dumps(pro, indent=2) + "\n"
open(f"{DST}/{DST}.kicad_pro", "w").write(pro)
shutil.copy(f"{SRC}/fp-lib-table", DST)
shutil.copytree(f"{SRC}/h-bridge.pretty", f"{DST}/h-bridge.pretty", dirs_exist_ok=True)
print("wrote", DST)
