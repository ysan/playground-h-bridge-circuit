# 回路図に、取り付け穴 H1〜H4 (Mechanical:MountingHole、M3) を足す (コンテナの中で動かす)
#   使い方: python3 h-bridge-v1/tools/add_mounting_holes_sch.py h-bridge-v1/h-bridge-v1.kicad_sch
# 穴の位置は、タミヤのユニバーサルプレート (3mm の穴、5mm 間隔) に合わせる (基板の側で決める)
import re, sys, uuid

LIB = "/usr/share/kicad/symbols/Mechanical.kicad_sym"
FP = "MountingHole:MountingHole_3.2mm_M3"
POS = [(335.28, 76.2), (350.52, 76.2), (365.76, 76.2), (381.0, 76.2)]


def block(text, start):
    # start の "(" から、対応する ")" までを返す
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("unbalanced")


path = sys.argv[1]
sch = open(path).read()
if '"Mechanical:MountingHole"' in sch:
    sys.exit("already added")

lib = open(LIB).read()
sym = block(lib, lib.index('(symbol "MountingHole"'))
sym = sym.replace('(symbol "MountingHole"', '(symbol "Mechanical:MountingHole"', 1)
sym = "\n".join("\t\t" + ln.lstrip("\t") if i == 0 else "\t" + ln for i, ln in enumerate(sym.split("\n")))
i = sch.index("(lib_symbols")
j = i + len(block(sch, i)) - 1          # lib_symbols の閉じカッコ
sch = sch[:j] + sym + "\n\t" + sch[j:]

root = re.search(r'\(instances\s*\(project "h-bridge-v1"\s*\(path "(/[^"]*)"', sch).group(1)


def prop(name, value, x, y, hide):
    h = "\n\t\t\t(hide yes)" if hide else ""
    return f'''		(property "{name}" "{value}"
			(at {x} {y} 0){h}
			(show_name no)
			(do_not_autoplace no)
			(effects
				(font
					(size 1.27 1.27)
				)
			)
		)
'''


out = []
for n, (x, y) in enumerate(POS, 1):
    out.append(f'''	(symbol
		(lib_id "Mechanical:MountingHole")
		(at {x} {y} 0)
		(unit 1)
		(body_style 1)
		(exclude_from_sim no)
		(in_bom no)
		(on_board yes)
		(in_pos_files yes)
		(dnp no)
		(uuid "{uuid.uuid4()}")
''' + prop("Reference", f"H{n}", x, round(y - 5.08, 2), False)
        + prop("Value", "M3", x, round(y - 3.175, 2), False)
        + prop("Footprint", FP, x, y, True)
        + prop("Datasheet", "", x, y, True)
        + prop("Description", "Mounting Hole without connection", x, y, True)
        + f'''		(instances
			(project "h-bridge-v1"
				(path "{root}"
					(reference "H{n}")
					(unit 1)
				)
			)
		)
	)
''')
note = f'''	(text "Mounting holes: M3, 90 x 70 mm pitch (fits Tamiya universal plate, 5 mm grid)"
		(exclude_from_sim no)
		(at 335.28 64.77 0)
		(effects
			(font
				(size 1.27 1.27)
			)
			(justify left)
		)
		(uuid "{uuid.uuid4()}")
	)
'''
k = sch.index("\t(sheet_instances")
sch = sch[:k] + "".join(out) + note + sch[k:]
open(path, "w").write(sch)
print("added H1-H4")
