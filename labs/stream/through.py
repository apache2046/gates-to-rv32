"""哪个输入能不经过任何寄存器，直通到哪个输出？读 Yosys 综合之后写出的 JSON 网表，从每个输入出发一路往前走，碰到触发器就停。

    python3 through.py build/skid.json skid
"""
import json
import sys

netlist = json.load(open(sys.argv[1], encoding="utf-8"))
top = netlist["modules"][sys.argv[2]]

# 每根线接到哪些单元的输入脚；每个单元的输出脚又是哪些线
feeds, outs = {}, {}
for name, cell in top["cells"].items():
    if "DFF" in cell["type"].upper():
        continue                                    # 触发器：路到这里就断了
    outs[name] = [b for pin, bits in cell["connections"].items() if cell["port_directions"][pin] == "output" for b in bits]
    for pin, bits in cell["connections"].items():
        if cell["port_directions"][pin] == "input":
            for b in bits:
                feeds.setdefault(b, set()).add(name)

ports = top["ports"]
owner = {}                                          # 每根线是哪些输出端口（同一根线可能接到两个端口）
for p, d in ports.items():
    if d["direction"] == "output":
        for b in d["bits"]:
            owner.setdefault(b, set()).add(p)
found = []
for p, d in ports.items():
    if d["direction"] != "input" or p in ("clk", "rst"):
        continue
    todo, seen = list(d["bits"]), set()
    while todo:
        b = todo.pop()
        if b in seen:
            continue
        seen.add(b)
        for c in feeds.get(b, ()):
            todo += outs[c]
    hit = sorted({o for b in seen for o in owner.get(b, ())}, key=list(ports).index)
    found += [f"{p} → {o}" for o in hit]
print(f"{sys.argv[2]} 的组合直通：" + ("、".join(found) if found else "没有"))
