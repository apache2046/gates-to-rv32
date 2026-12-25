"""把一个会失败的程序自动缩短（make shrink 调用）。

办法很笨，但是不用懂程序：删掉一部分再跑，如果还失败，就从删过的接着删；删了就不失败了，
说明这部分要紧，放回去。先一次删一半，删不动了再删四分之一、八分之一……直到一行一行地删也删不动为止。
这叫 delta debugging。最后再把剩下的常数换成更简单的试一试。

“还失败”是说这四条都成立：汇编得过去；模拟器上能正常停机；没有读过从来没写过的寄存器；
处理器的退休记录和模拟器不一致。第三条不能省：没写过的寄存器在 RTL 里是 x，在模拟器里是 0，
不加这一条，删着删着就会“缩短”成一个毫不相干的错误（--loose 就是不加，可以亲眼看看）。

用法：python3 verif/shrink.py --vvp build/tb_….vvp (--seed 7 [--len 300] [--wide] | 程序.s)
      [-o build/small.s] [--loose] [--json]
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvcheck  # noqa: E402
import rvcover  # noqa: E402
import rvgen  # noqa: E402
import rvsim  # noqa: E402
from env import tool_env  # noqa: E402

TMP = Path("build/shrink") / str(os.getpid())      # 每次运行用自己的目录，两个窗口一起跑也不会串
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
LIMIT = 20_000                          # 一个程序最多执行这么多条指令


class Unusable(Exception):
    """这个程序本身就不能用来测试；文字是原因。"""


def body(text: str) -> list[str]:
    """去掉注释和空行，剩下有内容的行。"""
    lines = [t.split("#")[0].rstrip() for t in text.split("\n")]
    return [t for t in lines if t.strip()]


def golden(lines: list[str], loose: bool = False) -> list[int]:
    """汇编，在模拟器上跑一遍，确认它是一个正常的程序。返回机器码。loose：读了没写过的寄存器也不管。"""
    try:
        words = rvasm.assemble("\n".join(lines) + "\n", 0, "small.s").words
        sim = rvsim.Sim("small")
        sim.load_words(words)
        written = {0}
        while not sim.done and sim.count < LIMIT:
            r = sim.step()
            i = rvsim.decode(r.insn)
            for f in rvcover.READS.get(rvsim.INSNS[i.name][0], ()):
                if getattr(i, f) not in written and not loose:
                    raise Unusable(f"读了从来没写过的寄存器 {rvsim.ABI[getattr(i, f)]}")
            written.add(r.rd)
    except (rvasm.AsmError, rvsim.SimError) as e:
        raise Unusable(str(e)) from None
    if not sim.done:
        raise Unusable(f"执行了 {LIMIT} 条指令还没有停机")
    return words


def compare(words: list[int], vvp: str, name: str = "缩短后的程序") -> str:
    """在 RTL 上跑一遍，和模拟器逐条核对。一致就返回空串，否则返回核对报告。"""
    TMP.mkdir(parents=True, exist_ok=True)
    hexf, trace = TMP / "x.hex", TMP / "x.trace"
    hexf.write_text("".join(f"{w:08x}\n" for w in words))
    trace.unlink(missing_ok=True)
    run = subprocess.run(["vvp", "-n", vvp, f"+hex={hexf}", f"+trace={trace}", f"+max={8 * LIMIT}"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=tool_env())
    if not trace.exists():
        sys.exit(f"仿真没有产生记录\n{run.stdout[-300:]}")
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        rc = rvcheck.main([str(hexf), "--trace", str(trace), "--quiet", "--name", name])
    return text.getvalue() if rc else ""


class Shrinker:
    def __init__(self, lines: list[str], vvp: str, loose: bool = False):
        self.lines, self.vvp, self.loose = lines, vvp, loose
        self.log: list[tuple[int, int, int, bool]] = []          # 每一次：当时多少行，从哪删，删几行，还失败吗

    def fails(self, lines: list[str]) -> bool:
        try:
            return bool(compare(golden(lines, self.loose), self.vvp))
        except Unusable:
            return False

    def cut(self) -> None:
        """一段一段地删，直到一行也不能再少。"""
        parts = 2
        while len(self.lines) >= 2:
            n = len(self.lines)
            size = max(1, n // parts)
            for at in range(0, n, size):
                fewer = self.lines[:at] + self.lines[at + size:]
                still = self.fails(fewer)
                self.log.append((n, at, min(size, n - at), still))
                if still:                                        # 这一段不要紧：真的删掉
                    self.lines, parts = fewer, max(parts - 1, 2)
                    break
            else:                                                # 每一段都要紧：切得更细再试
                if size == 1:
                    break
                parts = min(n, parts * 2)

    def simplify(self) -> None:
        """li 的常数换成 0、1、-1 再试。"""
        for k, line in enumerate(self.lines):
            t = line.split()
            if t and t[0] == "li" and t[2] not in ("0", "1", "-1"):
                for easy in ("0", "1", "-1"):
                    new = [*self.lines[:k], f"        li {t[1]} {easy}", *self.lines[k + 1:]]
                    if self.fails(new):
                        self.lines = new
                        break


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?")
    ap.add_argument("--vvp", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--len", dest="length", type=int, default=300)
    ap.add_argument("--wide", action="store_true")
    ap.add_argument("-o", "--output", default="build/small.s")
    ap.add_argument("--loose", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    text = Path(a.source).read_text(encoding="utf-8") if a.source else rvgen.generate(
        a.seed, length=a.length, wide=a.wide)
    first = body(text)
    s = Shrinker(first, a.vvp, a.loose)
    if not s.fails(first):
        print("这个程序并没有失败，换一个种子")
        return 1
    s.cut()
    s.simplify()
    if a.json:
        print(json.dumps({"lines": first, "log": s.log, "last": s.lines}, ensure_ascii=False))
        return 0
    sizes = [len(first)] + [n - k for n, _, k, still in s.log if still]
    show = sizes if len(sizes) <= 9 else [*sizes[:5], "…", *sizes[-3:]]
    print(f"{' → '.join(map(str, show))} 行，一共试了 {len(s.log)} 次")
    Path(a.output).write_text("\n".join(s.lines) + "\n", encoding="utf-8")
    print("\n".join(s.lines))
    print(compare(golden(s.lines, a.loose), a.vvp).rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
