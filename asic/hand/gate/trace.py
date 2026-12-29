"""从真实的程序里录下 ALU 每个周期看到的输入：data/alu_trace.txt，一行一个周期，“a b op”，十六进制。

    python3 trace.py                 重新录：流水线 core_trap 跑几个程序，各取一段
    vectors()                        读出来，给 power.py 用

包括气泡：流水线里没有指令的周期，ALU 的输入照样在变，照样耗电。
"""
from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

FILE = HERE / "data" / "alu_trace.txt"
PROGS = {"crc": "cpu/pipe/prog/crc.s", "sort": "cpu/pipe/prog/sort.s", "sieve": "cpu/pipe/prog/sieve.s", "copy": "cpu/pipe/prog/copy.s", "arith": "cpu/prog/arith.s", "bytes": "cpu/prog/bytes.s"}
OP = {0: "加", 8: "减", 1: "左移", 2: "有符号小于", 3: "无符号小于", 4: "异或", 5: "右移", 13: "算术右移", 6: "或", 7: "与"}
EACH = 600


def vcd_alu(path: Path) -> list[tuple[int, int, int]]:
    """波形文件里 u_alu 的 a、b、op，在每个时钟上升沿之前的值。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    head, body = text.split("$enddefinitions", 1)
    scope, ids, clk = [], {}, None
    for w in re.finditer(r"\$scope \w+ (\S+) \$end|\$upscope|\$var \w+ \d+ (\S+) (\S+)", head):
        if w[1]:
            scope.append(w[1])
        elif w[0].startswith("$upscope"):
            scope.pop()
        elif scope and scope[-1] == "u_alu" and w[3] in ("a", "b", "op"):
            ids[w[2]] = w[3]
        elif w[3] == "clk" and clk is None:
            clk = w[2]
    now, out, high = {"a": 0, "b": 0, "op": 0}, [], False
    for t in body.split("\n"):
        if t[:1] == "b":
            v, k = t[1:].split()
            if k in ids:
                now[ids[k]] = int(re.sub("[xz]", "0", v), 2)
        elif t[1:] == clk and t[0] in "01":
            if t[0] == "1" and not high:
                out.append((now["a"], now["b"], now["op"]))
            high = t[0] == "1"
    return out


def record() -> None:
    rows, build = [], HERE / "build" / "trace"
    build.mkdir(parents=True, exist_ok=True)
    for name, src in PROGS.items():
        r = subprocess.run(["make", "-C", str(ROOT / "cpu/trap"), f"wave-{name}", f"B={build}", f"SRC={ROOT / src}"], env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if r.returncode:
            sys.exit((r.stdout + r.stderr)[-800:])
        got = vcd_alu(build / f"{name}.vcd")
        rows += got[10:10 + EACH]
        print(f"{name:<8}{len(got):>7} 个周期，取 {len(got[10:10 + EACH])} 个")
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text("".join(f"{a:x} {b:x} {o:x}\n" for a, b, o in rows), encoding="utf-8")


def vectors() -> list[dict]:
    return [dict(zip(("a", "b", "op"), (int(x, 16) for x in t.split()))) for t in FILE.read_text(encoding="utf-8").split("\n") if t]


if __name__ == "__main__":
    record()
    n = Counter(v["op"] for v in vectors())
    print(f"一共 {sum(n.values())} 个周期：" + "，".join(f"{OP.get(k, hex(k))} {100 * v / sum(n.values()):.1f}%" for k, v in n.most_common()))
