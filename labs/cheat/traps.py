#!/usr/bin/env python3
"""工具的坑：traps/bad/ 里每个文件踩一个坑，traps/ok/ 里同名的文件是绕开的写法。这里两份都真的跑一遍。

    python3 -B traps.py                   全部；坑还在、绕开的写法管用，才算 PASS
    python3 -B traps.py seed import       只看这几个
    python3 -B traps.py --json            打印成 JSON，网页用它排版

换了工具版本以后跑一遍：FAIL 的那几行，多半是新版本把坑填上了。
现象有四种：崩溃（工具自己异常退出）、算错（收下了，结果不对）、不认（报错，不往下做）、只警告（说一句就照错的做）。
"""
from __future__ import annotations

import json
import re
import sys

from sim import HERE, SORRY, icarus, pool, sh, tidy, verilator

D = HERE / "traps"


def trial(tool: str, rel: str, flags: str) -> tuple[str, str]:
    """返回（结果, 工具说的那句话）。结果：通过 崩溃 算错 不认 只警告"""
    name = "trap_" + re.sub(r"\W", "_", rel[6:-3])
    if tool == "Yosys":
        rc, out = sh(["yosys", "-q", "-p", f"read_verilog -sv {rel}; hierarchy -top t; proc; opt; check"])
        said = next((x for x in out.split("\n") if "ERROR" in x or "Warning" in x), "")
        return ("不认" if rc else "只警告" if said else "通过"), said
    if tool == "Icarus":
        rc, out = icarus(name, "t", [rel])
    else:
        rc, out = verilator(name, "t", [rel], flags.split())
    out = "\n".join(t for t in tidy(out).split("\n") if SORRY not in t)
    if "编译不过" in out:
        first = next((x for x in out.replace("编译不过：", "").split("\n") if re.search(r"error|sorry|%Error", x)), out.split("\n")[0])
        return ("崩溃" if re.search(r"[Ii]nternal|Assertion failed|Aborting|Abort", out) and "syntax" not in out else "不认"), first
    if rc < 0 or rc in (134, 139) or "Assertion failed: (" in out:
        return "崩溃", next((x for x in out.split("\n") if "Assertion failed" in x or "Sorry" in x or "sorry" in x), f"退出码 {rc}")
    late = next((x for x in out.split("\n") if "compiler error" in x), "")       # 编译时没有说，vvp 装载时才拒绝
    if late:
        return "不认", late
    if "PASS" in out:
        return "通过", ""
    return ("算错", "") if "FAIL" in out else ("没有结论", out[-200:])


def one(name: str) -> dict:
    text = (D / "bad" / f"{name}.sv").read_text(encoding="utf-8")
    head = dict(re.findall(r"^// (工具|现象|说明|改法|开关)：(.*)$", text, re.M))
    body = "\n".join(t for t in text.split("\n") if not re.match(r"^// (工具|现象|说明|改法|开关)：", t)).strip("\n")
    ok = (D / "ok" / f"{name}.sv").read_text(encoding="utf-8").strip("\n")
    got, said = trial(head["工具"], f"traps/bad/{name}.sv", "")
    fixed, why = trial(head["工具"], f"traps/ok/{name}.sv", head.get("开关", ""))
    return {"name": name, "tool": head["工具"], "how": head["现象"], "say": head["说明"], "cure": head["改法"], "flag": head.get("开关", ""), "got": got, "fixed": fixed,
            "said": re.sub(r"^(?:%\w+: )?traps/\w+/\w+\.sv:\d+:(?:\d+:)? ?", "", said.replace(f"{HERE}/", "").replace("编译不过：", "")), "why": why, "bad": body, "good": ok, "ok": got == head["现象"] and fixed == "通过"}


def main(argv: list[str]) -> int:
    names = [a for a in argv if not a.startswith("-")] or (D / "order.txt").read_text(encoding="utf-8").split()
    rows = pool(one, names)
    bad = [r for r in rows if not r["ok"]]
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 1 if bad else 0
    for r in rows:
        if "-v" in argv or not r["ok"]:
            print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['tool']:<9} {r['name']:<16} 坑：{r['got']}（记的是{r['how']}） 绕开以后：{r['fixed']} {r['why'][:160]}\n       {r['said'][:170]}")
    print(f"PASS  {len(rows)} 个坑都还在，绕开的写法都管用" if not bad else f"FAIL  {len(bad)} 个和记的不一样")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
