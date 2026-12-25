"""几套测试各碰到了哪些“要紧的情形”，各多少次（make cover 调用）。只用模拟器数，不需要 RTL。

情形的清单在 tools/rvcover.py 里：每一条都对应处理器里一处容易写错的地方。最后一行是清单上没有、这里另外数的。
用法：python3 verif/cover.py [--json]
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import rvasm  # noqa: E402
import rvcover  # noqa: E402
import rvsim  # noqa: E402

B = Path("build/cover")
EXTRA = "访存的偏移超出 -128 – 127"
PROGS = "sum fib li bytes call hello arith mem branch jump".split()


def rand(name: str, *more: str) -> list[Path]:
    out = B / name
    subprocess.run([sys.executable, "-B", str(ROOT / "tools/rvgen.py"), "--emit", str(out), "--count", "20", "--seed", "1", *more], check=True,
                   stdout=subprocess.DEVNULL)
    return sorted(out.glob("*.hex"))


def count(files: list) -> dict[str, int]:
    c = rvcover.count(files, "basic,wide")
    c[EXTRA] = sum(s.name in rvsim.LOADS + rvsim.STORES and not -128 <= s.i.imm <= 127 for f in files for s in rvcover.steps(f))
    return c


def main() -> None:
    B.mkdir(parents=True, exist_ok=True)
    examples = [rvasm.assemble((ROOT / f"cpu/prog/{p}.s").read_text(encoding="utf-8"), 0, p).words for p in PROGS]
    official = [p for p in sorted((ROOT / "cpu/tests/hex/small/rv32ui").glob("*.hex")) if p.stem != "ma_data"]
    suites = {"10 个示例程序": examples, "41 个官方测试": official, "20 个随机程序": rand("rand"), "再加 --wide": rand("wide", "--wide")}
    table = {name: count(files) for name, files in suites.items()}
    if "--json" in sys.argv:
        print(json.dumps(table, ensure_ascii=False))
        return
    print("".join(f"{t:>{12 - sum(ord(c) > 255 for c in t)}}" for t in ("示例程序", "官方测试", "随机程序", "--wide")) + "   情形")
    for event in next(iter(table.values())):
        print("".join(f"{table[s][event] or '—':>12}" for s in table) + f"   {event}")


if __name__ == "__main__":
    main()
