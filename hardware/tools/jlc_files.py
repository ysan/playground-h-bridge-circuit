# JLCPCB の組み立て (PCBA) に送る、部品表と部品の位置のファイルを作る (make jlc から使う)
# 使い方: python3 tools/jlc_files.py <部品の一覧.csv> <位置.csv> <出力の頭>
# 対象は、回路図の LCSC の欄に番号がある部品だけ。欄がない部品は、自分で付ける
import csv, re, sys
parts, pos, out = sys.argv[1:4]
# KiCad と JLCPCB で、部品の 0 度の向きが違うもの (JLCPCB の部品データの 1 番ピンの位置と比べて決めた)
ROT = [(r"^SOIC-", 270)]
lcsc, groups = {}, {}
for r in csv.DictReader(open(parts)):
    if r["LCSC"]:
        lcsc[r["Ref"]] = r["LCSC"]
        groups.setdefault((r["LCSC"], r["Value"], r["Footprint"].split(":")[-1]), []).append(r["Ref"])
key = lambda s: (re.sub(r"\d", "", s), int(re.sub(r"\D", "", s)))
with open(out + "-bom.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])
    for (c, v, fp), refs in sorted(groups.items(), key=lambda g: key(min(g[1], key=key))):
        w.writerow([v, ",".join(sorted(refs, key=key)), fp, c])
seen = set()
with open(out + "-cpl.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in sorted(csv.DictReader(open(pos)), key=lambda r: key(r["Ref"])):
        if r["Ref"] not in lcsc: continue
        a = float(r["Rot"]) + next((d for p, d in ROT if re.search(p, r["Package"])), 0)
        w.writerow([r["Ref"], "%.3fmm" % float(r["PosX"]), "%.3fmm" % float(r["PosY"]), r["Side"].capitalize(), "%g" % (a % 360)])
        seen.add(r["Ref"])
assert seen == set(lcsc), set(lcsc) - seen
print(f"{len(seen)} parts, {len(groups)} kinds -> {out}-bom.csv, {out}-cpl.csv")
