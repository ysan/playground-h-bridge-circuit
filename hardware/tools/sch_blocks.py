# 回路図のファイルを、いちばん外側の項目 (symbol、wire、label など) ごとに分けて扱う小さな道具
import re

def split(text):
    lines = text.split("\n")
    head, blocks, cur = [], [], None
    for ln in lines:
        if cur is None and re.match(r"^\t\(", ln) and not ln.startswith("\t(lib_symbols") or (cur is None and ln.startswith("\t(lib_symbols")):
            cur = [ln]
            if ln.rstrip().endswith(")") and ln.count("(") == ln.count(")"):
                blocks.append(cur); cur = None
            continue
        if cur is not None:
            cur.append(ln)
            if ln == "\t)":
                blocks.append(cur); cur = None
            continue
        if blocks:
            blocks.append([ln])   # 閉じカッコなどの残り
        else:
            head.append(ln)
    return head, blocks

def kind(b):
    m = re.match(r"^\t\((\w+)", b[0]); return m.group(1) if m else None

def ref(b):
    for ln in b:
        m = re.search(r'\(property "Reference" "([^"]+)"', ln)
        if m: return m.group(1)

def at(b):
    for ln in b[:4]:
        m = re.search(r"\(at ([-\d.]+) ([-\d.]+)", ln)
        if m: return (float(m.group(1)), float(m.group(2)))

def pts(b):
    s = "\n".join(b)
    m = re.search(r"\(pts(.*?)\)\s*\n\s*\(stroke", s, re.S)
    return [(float(x), float(y)) for x, y in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", m.group(1))] if m else []
