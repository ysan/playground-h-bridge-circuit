"""KiCad のネットリスト (kicadsexpr 形式) を読み、ネットごとに、つながっている部品のピンを1行で並べる。

使い方: python3 netlist_summary.py out/h-bridge-v1.net
出力の例: /HIN_A  3  R5.1 U1.2(PA4) U2.2(HIN)
"""
import re
import sys


def parse(text):
    tok = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()"]+))')
    pos, stack = 0, [[]]
    while True:
        m = tok.match(text, pos)
        if not m:
            break
        pos = m.end()
        lp, rp, st, at = m.groups()
        if lp:
            stack.append([])
        elif rp:
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(st[1:-1] if st is not None else at)
    return stack[0][0]


def find(lst, key):
    return [e for e in lst if isinstance(e, list) and e and e[0] == key]


def value(lst, key):
    r = find(lst, key)
    return r[0][1] if r else None


def main():
    root = parse(open(sys.argv[1]).read())
    nets = find(root, "nets")[0]
    for net in find(nets, "net"):
        nodes = []
        for node in find(net, "node"):
            s = f"{value(node, 'ref')}.{value(node, 'pin')}"
            func = value(node, "pinfunction")
            if func:
                s += "(" + re.sub(r"_\d+$", "", func) + ")"   # KiCad は機能名の後ろにピン番号を付けるので外す
            nodes.append(s)
        nodes.sort()
        print(f"{value(net, 'name'):14s} {len(nodes):2d}  " + " ".join(nodes))


if __name__ == "__main__":
    main()
