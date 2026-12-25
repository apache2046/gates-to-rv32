#!/usr/bin/env python3
"""附录《测试台、断言与形式验证写法速查》里和仿真有关的例子，逐个运行、核对。make 的各个目标都调用它。

    python3 -B verif.py where               每个例子在 Icarus、Verilator 上各跑一遍：能跑的要通过，不能跑的要真的不能跑
    python3 -B verif.py caught              给每个测试台换上有错的电路，它必须说 FAIL
    python3 -B verif.py weak                七种不严的测试台：换上有错的电路，它照样说 PASS；改好以后就不会了
    python3 -B verif.py covflag             --coverage-user 加不加，覆盖组和 cover property 各有什么差别
    python3 -B verif.py stops|drive|readmem|random|waves        几张实测的表
    后面加 --json 打印成 JSON，网页用它排版
"""
from __future__ import annotations

import json
import re
import sys

from sim import B, HERE, build, icarus, pool, sh, tidy, verilator

# ───────────────────────── 例子：文件、顶层、哪个仿真器能跑 ─────────────────────────
EX = {
    "counter": ("tb_counter", ["rtl/counter.sv", "verif/tb_counter.sv"], "iv vl"),
    "score": ("tb_score", ["rtl/fifo.sv", "verif/tb_score.sv"], "iv vl"),
    "ooo": ("tb_ooo", ["verif/ooo.sv", "verif/tb_ooo.sv"], "iv vl"),
    "print": ("show_print", ["verif/show/print.sv"], "iv vl"),
    "when": ("show_when", ["verif/show/when.sv"], "iv vl"),
    "wait": ("show_wait", ["verif/show/wait.sv"], "iv vl"),
    "fork": ("show_fork", ["verif/show/fork.sv"], "iv vl"),
    "timeout": ("timeout", ["verif/timeout.sv"], "iv vl"),
    "queue": ("show_queue", ["verif/show/queue.sv"], "iv vl"),
    "assoc": ("show_assoc", ["verif/show/assoc.sv"], "vl"),
    "files": ("files", ["verif/files.sv"], "iv vl"),
    "rules": ("tb_score", ["rtl/fifo.sv", "verif/fifo_rules.sv", "verif/tb_score.sv"], "vl"),
    "class": ("tb_class", ["rtl/fifo.sv", "verif/tb_class.sv"], "vl"),
}
# 两个仿真器打印得不一样也算对的行：四态的 x；同一时刻里 $strobe 和 $monitor 谁先谁后；disable fork 停不停后台的进程
MAY_DIFFER = {"print": 4, "when": 2, "timeout": 1}
# 有错的电路 → 哪个例子、在哪个仿真器里抓。最后一项是要换掉的那个文件
CAUGHT = [
    ("counter", "iv", "bugs/counter_wrap_ignores_en.sv", "rtl/counter.sv"),
    ("counter", "iv", "verif/broken/eqx.sv", "rtl/counter.sv"),
    ("score", "iv", "bugs/fifo_ignores_full.sv", "rtl/fifo.sv"),
    ("score", "iv", "bugs/fifo_rptr_ignores_empty.sv", "rtl/fifo.sv"),
    ("score", "iv", "bugs/skid_forgets_spare.sv", "rtl/fifo.sv"),
    ("score", "iv", "bugs/hs_reg_half_speed.sv", "rtl/fifo.sv"),
    ("ooo", "iv", "verif/broken/ooo_wrong_slot.sv", "verif/ooo.sv"),
    ("ooo", "iv", "verif/broken/ooo_twice.sv", "verif/ooo.sv"),
    ("rules", "vl", "bugs/fifo_ignores_full.sv", "rtl/fifo.sv"),
    ("class", "vl", "bugs/fifo_ignores_full.sv", "rtl/fifo.sv"),
    ("class", "vl", "bugs/fifo_rptr_ignores_empty.sv", "rtl/fifo.sv"),
]


def one(name: str, tool: str, swap: tuple[str, str] | None = None) -> tuple[int, str]:
    top, files, _ = EX[name]
    defs = []
    if swap:
        files = [swap[0] if f == swap[1] else f for f in files]
        m = re.search(r"^module (\w+)", (HERE / swap[0]).read_text(encoding="utf-8"), re.M)
        defs = [f"-DDUT={m[1]}"] if name in ("score", "class") else []
    if name in ("class", "rules"):
        defs = [*defs, "--coverage-user"]                # 没有它，cover property 会被悄悄丢掉，覆盖组也不写出 .dat
    tag = f"ex_{name}" + (f"_{swap[0].split('/')[-1][:-3]}" if swap else "")
    args = [f"+verilator+coverage+file+build/{tag}.dat"] if "--coverage-user" in defs else []
    rc, out = (icarus if tool == "iv" else verilator)(tag, top, files, defs, args)
    return rc, tidy(out)


def where() -> dict[str, dict]:
    jobs = [(n, t) for n in EX for t in ("iv", "vl")]
    res = dict(zip(jobs, pool(lambda j: one(*j), jobs)))
    out = {}
    for n, (_, _, on) in EX.items():
        r = {}
        for t in ("iv", "vl"):
            rc, text = res[n, t]
            r[t] = rc == 0 and "FAIL" not in text and "编译不过" not in text
        same = True
        if on == "iv vl":
            a, b = (res[n, t][1].split("\n") for t in ("iv", "vl"))
            differ = [x for x in a if x not in b]
            if n not in ("counter", "score", "ooo"):                        # 这三个用 $urandom，次数本来就不一样
                same = len(differ) <= MAY_DIFFER.get(n, 0) and len(a) == len(b)
        out[n] = {**r, "ok": r == {"iv": "iv" in on, "vl": "vl" in on} and same, "why": "" if r["iv"] or "iv" not in on else res[n, "iv"][1][-600:],
                  "whyvl": "" if r["vl"] else res[n, "vl"][1][-600:]}
    return out


# ───────────────────────── 不严的测试台 ─────────────────────────
# 名字：（正确的电路, 有错的电路）。没写的都在 verif/broken/ 里
WEAK = {
    "eqx": ("rtl/counter.sv", ""),
    "nocheck": ("rtl/stage.sv", ""),
    "samealgo": ("fixed/avg.sv", ""),
    "leftover": ("rtl/hs_reg.sv", ""),
    "alwaysready": ("rtl/skid.sv", "bugs/skid_forgets_spare.sv"),
    "twostate": ("rtl/counter.sv", ""),
    "exitcode": ("rtl/counter.sv", ""),
}
# 不严的测试台对（正确的电路, 有错的电路）应当说什么：打印的结论 / 退出码。samealgo 连正确的电路也冤枉
WEAK_SAYS = {"samealgo": ("FAIL/0", "PASS/0"), "exitcode": ("PASS/0", "FAIL/0")}


def weak() -> dict[str, dict]:
    jobs = [(n, side, kind) for n in WEAK for side in ("weak", "strong") for kind in ("good", "broken")]

    def run(job):
        n, side, kind = job
        good, broken = WEAK[n]
        dut = good if kind == "good" else broken or f"verif/broken/{n}.sv"
        rc, out = icarus(f"w_{n}_{side}_{kind}", "tb", [dut, f"verif/{side}/{n}.sv"])
        return ("PASS" if "PASS" in out else "FAIL" if "FAIL" in out else "?") + f"/{rc}"
    res = dict(zip(jobs, pool(run, jobs)))
    out = {}
    for n in WEAK:
        r = {f"{side}_{kind}": res[n, side, kind] for side in ("weak", "strong") for kind in ("good", "broken")}
        want = WEAK_SAYS.get(n, ("PASS/0", "PASS/0"))
        last = "FAIL/1" if n == "exitcode" else "FAIL/0"
        r["ok"] = (r["weak_good"], r["weak_broken"]) == want and (r["strong_good"], r["strong_broken"]) == ("PASS/0", last)
        out[n] = r
    return out


# ───────────────────────── 几张表 ─────────────────────────
def both(top: str, file: str, runs: list[list[str]]) -> list[dict]:
    """编译一次，用不同的参数运行几次，两个仿真器各一份。"""
    exe = B / f"b_{top}.vvp"
    rc, out = sh(["iverilog", "-g2012", "-I.", "-s", top, "-o", exe, *file.split()])
    assert rc == 0, out
    sim, out = build(top, file.split())
    assert sim, out[-1500:]
    rows = []
    for a in runs:
        iv, vl, plain = sh(["vvp", "-n", exe, *a]), sh([sim, *a]), sh(["vvp", exe, *a])
        rows.append({"args": a, "iv": {"rc": iv[0], "out": iv[1]}, "vl": {"rc": vl[0], "out": vl[1]}, "vvp": {"rc": plain[0], "out": plain[1]}})
    return rows


def stops() -> list[dict]:
    src = (HERE / "verif" / "stops.sv").read_text(encoding="utf-8")
    code = {int(k): v.strip() for k, v in re.findall(r"^\s+(\d): (.+;)$", src, re.M)}
    out = []
    for how, r in enumerate(both("stops", "verif/stops.sv", [[f"+how={i}"] for i in range(8)])):
        row = {"code": code.get(how, "")}
        for t in ("iv", "vl"):
            text = r[t]["out"]
            row[t] = {"rc": r[t]["rc"], "on": "还在往下走" in text, "said": next((x for x in text.split("\n") if re.search(r"ERROR|FATAL|WARNING|%Error|%Fatal|%Warning|\$stop", x)), "")}
        row["prompt"] = "** VVP Stop" in r["vvp"]["out"]
        out.append(row)
    return out


DRIVE = {1: "@(negedge clk) d = …", 2: "@(posedge clk) d <= …", 3: "@(posedge clk) #1; d = …", 4: "@(posedge clk) d = …"}


def drive() -> list[dict]:
    rows = both("drive", "verif/drive.sv", [[f"+how={i}"] for i in DRIVE])
    get = lambda t: re.search(r"25 ns 收到 (\S)，35 ns 收到 (\S)", t).groups()                       # noqa: E731
    return [{"code": DRIVE[i], "iv": get(r["iv"]["out"]), "vl": get(r["vl"]["out"])} for i, r in zip(DRIVE, rows)]


HEX = {"ok": "正常", "missing": "文件不存在", "short": "只有 5 个字，存储器有 8 个", "long": "有 10 个字", "wide": "第一个字写了 33 位", "typo": "第 4 个字打成了 3g", "c_style": "照 C 的习惯写了 0x"}


def readmem() -> list[dict]:
    rows, out = both("readmem", "verif/readmem.sv", [[f"+f=verif/hex/{f}.hex"] for f in HEX]), []
    for f, r in zip(HEX, rows):
        row = {"file": f, "what": HEX[f]}
        for t in ("iv", "vl"):
            text = r[t]["out"]
            said = next((x for x in text.split("\n") if re.search(r"ERROR|WARNING|%Error|%Warning", x)), "")
            got = re.search(r"内容 (.+)", text)
            row[t] = {"rc": r[t]["rc"], "said": re.sub(r"^(ERROR|WARNING): verif/readmem\.sv:\d+: ", r"\1: ", said), "mem": got[1].split() if got else []}
        ys = B / f"rm_{f}.sv"
        ys.write_text("module y (input logic clk, input logic [2:0] a, output logic [31:0] q);\n    logic [31:0] mem [8];\n"
                      f'    initial $readmemh("verif/hex/{f}.hex", mem);\n    always_ff @(posedge clk) q <= mem[a];\nendmodule\n', encoding="utf-8")
        rc, text = sh(["yosys", "-p", f"read_verilog -sv {ys}; prep -top y; memory_collect; write_json {B}/rm_{f}.json"])
        said = next((re.sub(r"^.*?(Warning|ERROR): ?", r"\1: ", x) for x in text.split("\n") if "ERROR" in x or "Warning" in x), "")
        mem = []
        if rc == 0:
            cells = json.loads((B / f"rm_{f}.json").read_text(encoding="utf-8"))["modules"]["y"]["cells"].values()
            bits = next(c for c in cells if c["type"].startswith("$mem"))["parameters"]["INIT"]
            words = [bits[i:i + 32] for i in range(len(bits) - 32, -1, -32)]
            mem = ["".join("x" if set(w[i:i + 4]) == {"x"} else "X" if "x" in w[i:i + 4] else f"{int(w[i:i + 4], 2):x}" for i in range(0, 32, 4)) for w in words]
        row["ys"] = {"rc": rc, "said": said, "mem": mem}
        out.append(row)
    return out


def rand() -> list[dict]:
    r = both("show_random", "verif/show/random.sv", [[], ["+verilator+seed+5"]])
    split = lambda t: [x.split("\t") for x in tidy(t).split("\n") if x.count("\t") == 2]              # noqa: E731
    iv, vl, vl5 = split(r[0]["iv"]["out"]), split(r[0]["vl"]["out"]), split(r[1]["vl"]["out"])
    return [{"code": a[0], "iv": a[1], "vl": b[1], "vl5": c[1], "why": a[2]} for a, b, c in zip(iv, vl, vl5)]


def waves() -> list[dict]:
    exe = B / "dump.vvp"
    rc, out = sh(["iverilog", "-g2012", "-s", "dump", "-o", exe, "rtl/fifo.sv", "verif/dump.sv"])
    assert rc == 0, out
    rows = []
    for scope, fst in (("all", False), ("all", True), ("top", False), ("dut", False), ("last", False)):
        f = B / f"dump_{scope}.vcd"
        f.unlink(missing_ok=True)
        rc, out = sh(["vvp", "-n", exe, f"+scope={scope}", *(["-fst"] if fst else [])])
        head = f.read_bytes()
        names = re.findall(rb"\$var \w+ +\d+ \S+ (\S+)", head)
        rows.append({"scope": scope, "fst": fst, "bytes": len(head), "vars": len(names) if not fst else None, "mem": any(n.startswith(b"mem") for n in names)})
    return rows


def covflag() -> bool:
    """不加 --coverage-user：覆盖组的百分比照样对，但不写 .dat；cover property 一次也不数。"""
    good = True
    for word, flags, want in (("不加", [], "覆盖组 100%，cover property 数到 0 次"), ("加上", ["--coverage-user"], "覆盖组 100%，cover property 数到 1 次")):
        dat = B / f"covflag{len(flags)}.dat"
        dat.unlink(missing_ok=True)
        rc, out = verilator("covflag", "covflag", ["verif/covflag.sv"], flags, [f"+verilator+coverage+file+{dat}"])
        said = tidy(out)
        print(f"{word}：{said}，{'写出了' if dat.exists() else '没有写出'} .dat")
        good &= rc == 0 and said == want and dat.exists() == bool(flags)
    print("PASS  covflag" if good else "FAIL  covflag：和书上写的不一样")
    return good


def main(argv: list[str]) -> int:
    what = argv[0] if argv else ""
    js, brief = "--json" in argv, "--brief" in argv                       # --brief：只说有问题的和最后的合计
    if what == "where":
        rows = where()
        if js:
            print(json.dumps(rows, ensure_ascii=False))
        else:
            for n, r in rows.items():
                if brief and r["ok"]:
                    continue
                print(f"{'PASS' if r['ok'] else 'FAIL'}  {n:<9} Icarus {'能跑' if r['iv'] else '不认'}  Verilator {'能跑' if r['vl'] else '不认'}" + ("" if r["ok"] else f"\n{r['why']}\n{r['whyvl']}"))
            iv, vl = (sum(r[t] for r in rows.values()) for t in ("iv", "vl"))
            if all(r["ok"] for r in rows.values()):
                print(f"PASS  {len(rows)} 个例子：Icarus 能跑 {iv} 个，Verilator 能跑 {vl} 个，都通过，两边的输出一致")
        return 0 if all(r["ok"] for r in rows.values()) else 1
    if what == "caught":
        res = pool(lambda c: one(c[0], c[1], (c[2], c[3])), CAUGHT)
        bad = 0
        for (n, tool, wrong, _), (rc, text) in zip(CAUGHT, res):
            ok = rc != 0 and "编译不过" not in text
            bad += not ok
            first = next((t for t in text.split("\n") if re.search(r"ns：|FAIL|Assertion failed", t)), "")
            first = re.sub(r"^\[\d+\] %\w+: ", "", first)
            if not (brief and ok):
                print(f"{'抓住' if ok else '漏掉'}  {n:<8} {wrong:<34} {first}")
        print(f"PASS  {len(CAUGHT)} 次换上有错的电路，全部被抓住" if not bad else f"FAIL  漏掉 {bad} 次")
        return 1 if bad else 0
    if what == "covflag":
        return 0 if covflag() else 1
    if what == "weak":
        rows = weak()
        if js:
            print(json.dumps(rows))
        else:
            for n, r in rows.items():
                if brief and r["ok"]:
                    continue
                print(f"{'PASS' if r['ok'] else 'FAIL'}  {n:<12} 不严的：对 {r['weak_good']} 错 {r['weak_broken']}    改好的：对 {r['strong_good']} 错 {r['strong_broken']}")
            if all(r["ok"] for r in rows.values()):
                print(f"PASS  {len(rows)} 种不严的测试台都放过了有错的电路，改好以后都抓得住")
        return 0 if all(r["ok"] for r in rows.values()) else 1
    if what in ("stops", "drive", "readmem", "random", "waves"):
        rows = {"stops": stops, "drive": drive, "readmem": readmem, "random": rand, "waves": waves}[what]()
        print(json.dumps(rows, ensure_ascii=False) if js else "\n".join(str(r) for r in rows))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
