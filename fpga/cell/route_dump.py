"""由 nextpnr 自己执行（--post-route）：布完线以后，把每根信号用到的线段、穿过的开关写成 JSON。

ctx 是 nextpnr 给脚本的对象，芯片上的每根线（wire）、每个开关（pip）、它们的延迟都能从它那里问到。
"""
import json
import os

out = {}
for name, net in ctx.nets:  # noqa: F821
    if net.driver.cell is None:
        continue
    steps = {}
    for wire, pm in net.wires:
        xs, ys = [], []
        for p in list(ctx.getPipsDownhill(wire)) + list(ctx.getPipsUphill(wire)):  # noqa: F821  一根线能接到的开关散布在哪些格子里，它就有多长
            at = ctx.getPipLocation(p)  # noqa: F821
            xs.append(at.x)
            ys.append(at.y)
        rec = {"wire": str(wire), "x": [min(xs, default=0), max(xs, default=0)], "y": [min(ys, default=0), max(ys, default=0)], "from": "", "ns": ctx.getWireDelay(wire).maxDelay()}  # noqa: F821
        if str(pm.pip) != "None":
            at = ctx.getPipLocation(pm.pip)  # noqa: F821
            rec.update({"from": str(ctx.getPipSrcWire(pm.pip)), "at": [at.x, at.y], "ns": rec["ns"] + ctx.getPipDelay(pm.pip).maxDelay()})  # noqa: F821
        steps[str(wire)] = rec
    out[name] = {"driver": str(net.driver.cell.bel), "sinks": [[str(u.cell.bel), u.port] for u in net.users], "wires": steps}
with open(os.environ["ROUTE_OUT"], "w") as f:
    json.dump(out, f)
