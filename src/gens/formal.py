"""形式验证（formal）一章的数据图和表。求解时间存在 engines.json、scale.json 里（make engines、make scale 重新量），构建时只读出来。"""
import json
import re

import chart
from genlib import chart_figure, code, gen, need, run, table

LAB = "labs/formal"


def _store(pg, name: str) -> dict:
    return json.loads(pg.path(f"./{name}").read_text(encoding="utf-8"))


@gen("formal_engines")
def engines(pg, pos, kw, cap):
    run("make engines-show", LAB, deps=["labs/formal/engines.json"])
    data = _store(pg, "engines.json")
    charts, rows = [], []
    for job in data["jobs"]:
        rs = sorted(job["rows"], key=lambda r: (not r["ok"], r["cpu"]))
        bars = [(r["engine"] + ("，有不变式" if r["note"] else "") + ("" if r["ok"] else "，没做完"), r["cpu"] if r["ok"] else data["limit"]) for r in rs]
        charts.append(chart.hbar_chart(bars, title=job["title"], unit=" s", w=404))
        rows += [[job["title"], code(r["engine"]), f"{r['cpu']:.1f}" if r["ok"] else f"超过 {data['limit']}"] for r in rs]
    return chart_figure(pg, charts, cap, ["题目", "引擎", "处理器时间（s）"], rows, ident="formal_engines", align="..r")


@gen("formal_scale")
def scale(pg, pos, kw, cap):
    """keys=uart,mul 选哪几组画出来。纵轴都是处理器时间（秒），每组各用各的刻度"""
    run("make scale-show", LAB, deps=["labs/formal/scale.json"])
    data = _store(pg, "scale.json")
    charts, rows = [], []
    for key in kw["keys"].split(","):
        s = data["sets"][key]
        done = [r for r in s["rows"] if r["ok"]]
        left = "；".join(f"{s['param']} = {r['n']}：{s['limit']} 秒处理器时间还没有答案" for r in s["rows"] if not r["ok"])
        charts.append(chart.col_chart([r["cpu"] for r in done], [str(r["n"]) for r in done], title=s["title"], xlabel=s["param"], unit=" s", pw=300, h=210, note=left))
        rows += [[s["title"], f"{s['param']} = {r['n']}", f"{r['cpu']:.1f}" if r["ok"] else f"超过 {s['limit']}"] for r in s["rows"]]
    return chart_figure(pg, charts, cap, ["题目", "参数", "处理器时间（s）"], rows, ident=kw.get("id", "formal_scale"), align="..r")


@gen("formal_matrix")
def matrix(pg, pos, kw, cap):
    out = run("make matrix", LAB).out
    rows = []
    for bug in ("lap", "full32", "push", "elseif"):
        ln = need(out, rf"^(fifo_{bug} .*)$", cast=None)
        cells = re.split(r"\s{2,}", ln.strip())
        if len(cells) != 6:
            pg.errors.append(f"formal_matrix：这一行认不出来：{ln}")
            continue
        row = [code(cells[0])]
        for c in cells[1:5]:
            m = re.match(r"(\d+)/(\d+)(?:，第 (\d+) 个)?", c)
            row.append(f"{m.group(1)} / {m.group(2)}" + (f"，第 {m.group(3)} 个周期" if m.group(3) else ""))
        rows.append(row + [cells[5].replace("，", "，<code>", 1) + "</code>"])
    return table(["错误版本", "随机，16 深", "随机 <code>+mix</code>，16 深", "随机，4 深", "随机 <code>+mix</code>，4 深", "有界检查，4 深"], rows)
