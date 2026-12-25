#!/usr/bin/env python3
"""把 rtl/ 里的全部例子过一遍三件工具。make 的各个目标都调用它。

    python3 -B run.py lint                 Verilator -Wall：每个模块单独当顶层，一条警告都不许有
    python3 -B run.py synth                Yosys：每个模块都能综合，没有报错也没有警告
    python3 -B run.py sim                  Icarus：tb/ 里的测试台全部跑一遍
    python3 -B run.py used                 每个例子是不是都有测试台用到
    python3 -B run.py bugs                 把某一份换成 bugs/ 里写错的，看测试台抓不抓得住
    python3 -B run.py lint rtl/skid.sv     只做一个文件
    python3 -B run.py sim -v               出错时把前几条也打印出来
"""
from __future__ import annotations

import concurrent.futures as cf
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

ENV = tool_env()
B = HERE / "build"
PKG = ["rtl/alu_pkg.sv", "rtl/pkt_pkg.sv"]                        # 包排在最前面
RTL = PKG + sorted(str(p.relative_to(HERE)) for p in (HERE / "rtl").glob("*.sv") if not p.stem.endswith("_pkg"))
USES = {"two_regs": ["reg_w"]}              # 例化了别的模块的，lint 时要一起给
# 测试台 → 额外的编译参数（同一个测试台换着测几种设计）
BENCHES = [("tb_comb", ""), ("tb_add", ""), ("tb_seq", ""), ("tb_reset", ""), ("tb_mem", ""), ("tb_lfsr", ""), ("tb_arb", ""),
           ("tb_stream", "-DDUT=hs_reg"), ("tb_stream", "-DDUT=skid"), ("tb_stream", "-DDUT=fifo")]


def sh(cmd: list[str], timeout: int = 300) -> tuple[int, str]:
    r = subprocess.run(cmd, cwd=HERE, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def tops(files: list[str]) -> list[tuple[str, str]]:
    """文件 → 里面的模块名。包没有模块，跳过。"""
    out = []
    for f in files:
        out += [(f, m) for m in re.findall(r"^module (\w+)", (HERE / f).read_text(encoding="utf-8"), re.M)]
    return out


def lint_one(job: tuple[str, str]) -> tuple[str, str]:
    f, top = job
    text = (HERE / f).read_text(encoding="utf-8")
    need = [p for p in PKG if Path(p).stem + "::" in text] + [f"rtl/{m}.sv" for m in USES.get(top, [])] + [f]     # 只给它用到的文件
    rc, out = sh(["verilator", "--lint-only", "-Wall", "-Wno-DECLFILENAME", "--quiet", "--top-module", top, *need])
    return top, "" if rc == 0 and "%Warning" not in out else out.strip()


def synth_one(job: tuple[str, str]) -> tuple[str, str]:
    f, top = job
    script = f"read_verilog -sv {' '.join(RTL)}; hierarchy -check -top {top}; proc; flatten; opt; memory -nomap; opt; check -assert"
    rc, out = sh(["yosys", "-p", script])
    bad = [t for t in out.splitlines() if t.startswith("Warning:") or "ERROR" in t]
    return top, "\n".join(bad) if rc or bad else ""


def sim(bench: str, flag: str, swap: dict[str, str] | None = None, tag: str = "") -> tuple[bool, str]:
    """编译并运行一个测试台。swap 把某个 rtl 文件换成另一份。返回（通过没有, 最后一行有用的输出）。"""
    files = [swap.get(f, f) if swap else f for f in RTL]
    exe = B / f"{bench}{re.sub(r'[^a-z_]', '', flag.lower())}{tag}.vvp"
    rc, out = sh(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", bench, *flag.split(), "-o", str(exe), *files, f"tb/{bench}.sv"])
    msg = [t for t in out.splitlines() if "sorry: constant selects in always_" not in t and t.strip()]
    if rc:
        return False, "编译不过：" + (msg[0] if msg else "")
    rc, out = sh(["vvp", "-n", str(exe)])
    lines = [t for t in msg + out.splitlines() if t.strip() and not t.startswith("$finish") and "$finish called" not in t]
    last = next((t for t in reversed(lines) if t.startswith(("PASS", "FAIL"))), lines[-1] if lines else "没有输出")
    return rc == 0 and last.startswith("PASS"), last


def pool(fn, jobs, n: int = 4):
    with cf.ThreadPoolExecutor(n) as p:
        return list(p.map(fn, jobs))


def main(argv: list[str]) -> int:
    what = argv[0] if argv else "sim"
    files = [a for a in argv[1:] if not a.startswith("-")] or [f for f in RTL if f not in PKG]
    B.mkdir(exist_ok=True)
    if what in ("lint", "synth"):
        res = pool(lint_one if what == "lint" else synth_one, tops(files))
        bad = [(t, msg) for t, msg in res if msg]
        for t, msg in bad:
            print(f"{t}：\n  " + msg.replace("\n", "\n  "))
        name = "lint 干净" if what == "lint" else "综合通过"
        print(f"PASS  {name}：{len(res)} 个模块" if not bad else f"FAIL  {len(bad)} 个模块有问题")
        return 1 if bad else 0
    if what == "sim":
        res = pool(lambda b: sim(*b), BENCHES)
        for ok, last in res:
            print(last if ok or last.startswith("FAIL") else "FAIL  " + last)
        if "-v" in argv:                          # 出错时想看前几条：python3 -B run.py sim -v
            for (b, flag), (ok, _) in zip(BENCHES, res):
                if not ok:
                    exe = B / f"{b}{re.sub(r'[^a-z_]', '', flag.lower())}.vvp"
                    print("\n".join(sh(["vvp", "-n", str(exe)])[1].splitlines()[:12]))
        return 0 if all(ok for ok, _ in res) else 1
    if what == "bugs":
        todo = sorted((HERE / "bugs").glob("*.sv"))
        stems = sorted((Path(f).stem for f in RTL), key=len, reverse=True)

        def hunt(p: Path):
            good = next(s for s in stems if p.stem.startswith(s + "_"))          # skid_forgets_spare → skid
            swap = {f"rtl/{good}.sv": f"bugs/{p.name}"}
            text = {b: (HERE / "tb" / f"{b}.sv").read_text(encoding="utf-8") for b, _ in BENCHES}
            first = [x for x in BENCHES if re.search(rf"\b{good}\b\s*#?\(?|DUT={good}\b", text[x[0]] if not x[1] else x[1])]
            for b, flag in first + [x for x in BENCHES if x not in first]:     # 先试用得到它的测试台
                ok, last = sim(b, flag, swap, "_" + p.stem)
                if not ok:
                    return p, b, last
            return p, "", ""
        missed = 0
        for p, b, last in pool(hunt, todo):
            missed += not b or "编译不过" in last                                  # 编译不过不算抓住
            print(f"{p.stem:<26} " + (f"{b}：{last}" if b else "没有一个测试台发现"))
        print(f"PASS  {len(todo)} 份写错的全部被抓住" if not missed else f"FAIL  {missed} 份蒙混过关")
        return 1 if missed else 0
    if what == "used":                                                        # 每个例子都要有测试台用到它
        text = "\n".join(p.read_text(encoding="utf-8") for p in (HERE / "tb").glob("*.sv")) + " ".join(f for _, f in BENCHES)
        text += (HERE / "rtl" / "two_regs.sv").read_text(encoding="utf-8")       # reg_w 在 two_regs 里用到
        idle = [m for _, m in tops(files) if not re.search(rf"\b{m}\b\s*(#|u_|dut)|DUT={m}\b", text)]
        print(f"PASS  {len(tops(files))} 个例子都有测试台" if not idle else "FAIL  没有测试台用到：" + "、".join(idle))
        return 1 if idle else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
