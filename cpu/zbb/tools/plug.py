"""把一张指令表装进课程的汇编器、模拟器和随机程序生成器，然后照常运行它们。

同目录的 rvasm.py、rvsim.py、rvgen.py、rvcheck.py、rvtests.py 各只有一行，都转到这里：先载入 tools/ 里真正的那一个，装上表，再运行。
于是 cpu.mk 里的每一个目标（make iss-… cosim-… random …）都多认识了表里的指令，tools/ 一个字也不用改。

表的格式见 ex/isa.py。用哪一张由环境变量 ZTABLE 决定（Makefile 会设好）。
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:] = [p for p in sys.path if Path(p or ".").resolve() != HERE]        # 这个目录里的同名文件不能挡住真正的工具
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvgen  # noqa: E402
import rvsim  # noqa: E402

FORMS = {"R": "rd, rs1, rs2", "R1": "rd, rs1", "SH": "rd, rs1, 移位量"}


class TableError(Exception):
    """表里有一行写得不合格式：告诉读者是哪一行、哪一栏。"""


def load(path: str | Path) -> dict:
    spec = importlib.util.spec_from_file_location("ztable_" + str(abs(hash(str(path)))), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return check(mod.ZBB)


def check(table: dict) -> dict:
    out = {}
    for name, row in table.items():
        if len(row) != 6:
            raise TableError(f"{name}：一行要有 6 栏（写法、opcode、funct3、funct7、rs2 那一格、做什么），这里有 {len(row)} 栏")
        form, op, f3, f7, field, fn = row
        if form not in FORMS:
            raise TableError(f"{name}：写法只能是 {'、'.join(FORMS)}，不能是 {form!r}")
        for what, v, bits in (("opcode", op, 7), ("funct3", f3, 3), ("funct7", f7, 7)) + ((("rs2 那一格", field, 5),) if form == "R1" else ()):
            if not isinstance(v, int) or not 0 <= v < 1 << bits:
                raise TableError(f"{name}：{what} 要填一个 {bits} 位的数，现在是 {v!r}")
        if form != "R1" and field is not None:
            raise TableError(f"{name}：写法是 {form} 时，rs2 那一格由操作数决定，这一栏填 None")
        if not callable(fn):
            raise TableError(f"{name}：最后一栏要填一个函数，例如 lambda a, b: a & ~b")
        out[name] = row
    return out


def install(table: dict) -> None:
    """三处各登记一遍。"""
    for name, (form, op, f3, f7, field, fn) in table.items():
        # ── 汇编器：R1 当作一条藏起来的 R 型指令，rs2 固定 ──
        if form == "R1":
            rvasm.OPCODES[name + "/r"] = ("R", op, f3, f7)
            rvasm.PSEUDO[name, 2] = [f"{name}/r {{0}}, {{1}}, x{field}"]
        else:
            rvasm.PSEUDO.pop((name, 3), None)
            rvasm.OPCODES[name] = (form, op, f3, f7)
        # ── 模拟器：译码表和运算表 ──
        rvsim.KINDS.setdefault("R1", (0xFFF0_707F, "rd, rs1"))
        match = f7 << 25 | (field or 0) << 20 | f3 << 12 | op
        rvsim.INSNS[name] = (form, match)
        rvsim.BY_OPCODE.setdefault(op, []).append((rvsim.KINDS[form][0], match, name))
        if form == "SH":
            rvsim.ALU_IMM[name] = name + "/i"
            rvsim.ALU[name + "/i"] = fn
        elif form == "R1":
            rvsim.ALU[name] = lambda a, b, fn=fn: fn(a, 0)
        else:
            rvsim.ALU[name] = fn
    rvsim._decoded.clear()

    # ── 随机程序：多一类 zbb ──
    rows = list(table.items())

    def zbb(self, avoid: tuple = ()) -> list[str]:
        name, (form, *_) = self.pick(rows)
        rs1, rs2, n = self.src(), self.src(), self.pick([0, 1, 31, self.rand(32), self.rand(32)])
        rd = self.dest(avoid)
        return [f"{name} {rd}, {rs1}" + ("" if form == "R1" else f", {rs2}" if form == "R" else f", {n}")]
    rvgen.MIX["zbb"] = (24, "", "Zbb 的位操作指令")
    rvgen.Generator.zbb = zbb


def run(tool: str) -> int:
    path = os.environ.get("ZTABLE")
    if path:
        try:
            install(load(path))
        except TableError as e:
            print(f"FAIL  {path}：{e}")
            return 1
    mod = {"rvasm": rvasm, "rvsim": rvsim, "rvgen": rvgen}.get(tool) or __import__(tool)
    if tool == "rvtests" and os.environ.get("ZTESTS"):
        mod.HEX = Path(os.environ["ZTESTS"]).resolve()                         # 换一个目录里的指令测试：官方的 Zbb 测试在 tests/hex
    return mod.main(sys.argv[1:]) or 0
