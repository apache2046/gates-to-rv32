#!/usr/bin/env python3
"""把一种错误写法交给三件工具，看它们各说什么。

    python3 -B say.py hold             bad/hold.sv：Icarus、Verilator、Yosys 的原话，和 Yosys 综合出来的元件
    python3 -B say.py --fixed          fixed/ 里改好的全部过一遍：三件工具都不许有意见
    python3 -B say.py                  全部错误写法（--json 给网页用）
    python3 -B say.py --nosyn          只属于测试台的写法放进设计里，Yosys 收不收
    python3 -B say.py --always         漏了一条路：always_comb、always @*、always_latch 各得到什么待遇
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import svcells  # noqa: E402
from env import tool_env  # noqa: E402
from made import parse  # noqa: E402

ENV = tool_env()
DEPS = {"typo": ["rtl/mux2.sv"]}


def sh(cmd: list[str]) -> tuple[int, str]:
    r = subprocess.run(cmd, cwd=HERE, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def icarus(files: list[str], top: str) -> tuple[bool, list[str]]:
    """返回（编译过没过, 它说的话）。"""
    rc, out = sh(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", top, "-o", "/dev/null", *files])
    said = [t.strip() for t in out.splitlines() if t.strip() and "sorry: constant selects in always_" not in t and "error(s)" not in t]
    return rc == 0, said


def verilator(files: list[str], top: str) -> tuple[bool, list[str]]:
    rc, out = sh(["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--quiet", "--top-module", top, *files])
    seen, said = set(), []
    for t in out.splitlines():
        m = re.match(r"%(Warning|Error)(?:-(\w+))?: (?:\S+\.sv:\d+:\d+: )?(.*)", t)
        if m and "Exiting due to" not in t and (m.group(2) or m.group(3)) not in seen:
            seen.add(m.group(2) or m.group(3))
            said.append(f"{m.group(2) + '：' if m.group(2) else ''}{m.group(3)}")
    return rc == 0, said


def yosys(files: list[str], top: str) -> tuple[bool, list[str], str]:
    script = f"read_verilog -sv {' '.join(files)}; hierarchy -top {top}; proc; flatten; opt; memory -nomap; opt -mux_undef; check; stat -width"
    rc, out = sh(["yosys", "-p", script])
    said = []
    for t in out.splitlines():
        t = re.sub(r"^\S+\.sv:\d+: ", "", t.strip())
        if t.startswith("Warning:") or "ERROR" in t:
            t = re.sub(r"^Warning: |^ERROR: ", "", t)
            said.append(re.sub(r"\s+", " ", t).rstrip(":"))
    return rc == 0, list(dict.fromkeys(said)), made(out) if rc == 0 else ""


def made(out: str) -> str:
    """综合出来的元件，写成一行字。"""
    return svcells.text({"cells": parse(out)})


def one(name: str, folder: str) -> dict:
    top = f"{name}_bad" if folder == "bad" else name
    files = DEPS.get(name, []) + [f"{folder}/{name}.sv"]
    io, isay = icarus(files, top)
    vo, vsay = verilator(files, top)
    yo, ysay, cells = yosys(files, top)
    return {"name": name, "icarus": {"ok": io, "said": isay}, "verilator": {"ok": vo, "said": vsay}, "yosys": {"ok": yo, "said": ysay, "made": cells}}


def nosyn() -> list[dict]:
    """nosyn/ 里的每一份：Yosys 收下、收下但警告、还是报错。第一行注释说后果，第二行写着应当是哪一种。"""
    rows = []
    for f in sorted((HERE / "nosyn").glob("*.sv")):
        lines = f.read_text(encoding="utf-8").split("\n")
        ok, said, cells = yosys([str(f.relative_to(HERE))], "t")
        body = lines[next(i for i, t in enumerate(lines) if t == ");") + 1:]
        rows.append({"name": f.stem, "why": lines[0][3:], "want": lines[1].split("：")[1], "got": "报错" if not ok else "警告" if said else "收下",
                     "said": said, "made": cells, "code": "\n".join(t[4:] for t in body if t.strip() and t != "endmodule")})
    return rows


def flavours() -> int:
    """lang/always/：同一个“漏了一条路”，三种 always 各得到什么待遇。"""
    for name, label in (("comb", "always_comb"), ("star", "always @*"), ("latch", "always_latch")):
        files = [f"lang/always/{name}.sv"]
        _, vsay = verilator(files, name)
        ok, ysay, cells = yosys(files, name)
        v = "警告 " + vsay[0].split("：")[0] if vsay else "没有意见"
        y = "报错，不肯综合" if not ok else ("警告，照样做出" if ysay else "没有意见，做出") + cells.replace(" × 1", "")
        print(f"{label:<14}Verilator {v}{' ' * (12 - len(v) - sum(ord(c) > 0x2E7F for c in v))}Yosys {y}")
    return 0


def main(argv: list[str]) -> int:
    if "--always" in argv:
        return flavours()
    if "--nosyn" in argv:
        rows = nosyn()
        if "--json" in argv:
            print(json.dumps(rows, ensure_ascii=False))
            return 0
        for r in rows:
            print(f"{r['got']}  {r['name'][3:]:<10} {r['said'][0] if r['said'] else r['made']}")
        bad = [r["name"] for r in rows if r["got"] != r["want"]]
        print(f"PASS  {len(rows)} 种只属于测试台的写法，Yosys 的反应和文件里写的一样" if not bad else "FAIL  反应变了：" + "、".join(bad))
        return 1 if bad else 0
    folder = "fixed" if "--fixed" in argv else "bad"
    names = [a for a in argv if not a.startswith("--")] or sorted(p.stem for p in (HERE / folder).glob("*.sv"))
    rows = [one(n, folder) for n in names]
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    if folder == "fixed":
        dirty = [r["name"] for r in rows if any(r[t]["said"] or not r[t]["ok"] for t in ("icarus", "verilator", "yosys"))]
        print(f"PASS  fixed/ 里 {len(rows)} 份改好的，三件工具都没有意见" if not dirty else "FAIL  还有意见：" + "、".join(dirty))
        return 1 if dirty else 0
    for r in rows:
        if len(rows) > 1:
            print(f"── {r['name']} ──")
        for key, label in (("icarus", "Icarus"), ("verilator", "Verilator"), ("yosys", "Yosys")):
            x = r[key]
            word = "不肯收：" if not x["ok"] and key != "verilator" else ""
            print(f"{label}：" + (word + "\n    ".join(x["said"][:3]) if x["said"] else "没有意见"))
        if r["yosys"]["made"]:
            print(f"综合成：{r['yosys']['made']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
