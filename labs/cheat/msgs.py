#!/usr/bin/env python3
"""报错怎么读：msgs/ 里每个小文件引出一句典型的话，这里真的去引，再把原话抄下来。

    python3 -B msgs.py                       全部
    python3 -B msgs.py verilator --json      只做一件工具，打印成 JSON，网页用它排版

每个文件开头三行：找（这句话要匹配的正则）、意思、办法；要连别的文件一起给工具时多一行“参数”。
"""
from __future__ import annotations

import json
import re
import sys

from sim import B, HERE, pool, sh

D = HERE / "msgs"


def one(job) -> dict:
    tool, p = job
    text = p.read_text(encoding="utf-8")
    head = dict(re.findall(r"^// (找|意思|办法|参数)：(.*)$", text, re.M))
    rel, extra = str(p.relative_to(HERE)), head.get("参数", "").split()
    if tool == "iverilog":
        rc, out = sh(["iverilog", "-g2012", "-Wall", *(() if "timescale" in p.stem else ("-Wno-timescale",)), "-y", "rtl", "-Y", ".sv", "-s", "t", "-o", B / f"msg_{p.stem}.vvp", *extra, rel])
    elif tool == "verilator":
        rc, out = sh(["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--top-module", "t", *extra, rel])
    else:
        rc, out = sh(["yosys", "-q", "-p", f"read_verilog -sv {rel}; hierarchy -check -top t; proc; opt; check"])
    line = next((x for x in out.split("\n") if re.search(head["找"], x)), "")
    said = re.sub(r"^(%\w+(?:-\w+)?): msgs/\S+?:\d+:(?:\d+:)? ?", r"\1: ", line.replace(f"{HERE}/", ""))         # 只留话本身，去掉前面的文件名、行号
    said = re.sub(r"^msgs/\S+?:\d+: ?", "", said).strip()
    if len(said) < 16 and "error" in said:                                     # 只有“syntax error”三个字：把下一句也带上
        nxt = out.split("\n")[out.split("\n").index(line) + 1:][:1]
        said += "".join("\n" + re.sub(r"^msgs/\S+?:\d+: ?", "", x.replace(f"{HERE}/", "")) for x in nxt)
    code = "\n".join(t for t in text.split("\n") if not re.match(r"^// (找|意思|办法|参数)：", t)).strip("\n")
    return {"tool": tool, "name": p.stem, "said": said, "mean": head["意思"], "cure": head["办法"], "stops": rc != 0, "code": code, "ok": bool(line), "out": "" if line else out[-700:]}


def main(argv: list[str]) -> int:
    tools = [a for a in argv if not a.startswith("-")] or ["iverilog", "verilator", "yosys"]
    order = {}
    for t in tools:                                                            # 按 mkmsgs 写下的次序：文件的修改时间不可靠，用文件名
        order[t] = sorted((D / t).glob("*.sv"))
    rows = pool(one, [(t, p) for t in tools for p in order[t]])
    bad = [r for r in rows if not r["ok"]]
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 1 if bad else 0
    for r in rows:
        if "-v" in argv or not r["ok"]:
            print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['tool']:<10} {r['name']:<16} {'停' if r['stops'] else '  '} {r['said']}" + (f"\n{r['out']}" if not r["ok"] else ""))
    print(f"PASS  {len(rows)} 句典型的话都引出来了" if not bad else f"FAIL  {len(bad)} 个文件没有引出那句话")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
