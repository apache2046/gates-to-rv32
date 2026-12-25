"""检查练习 hole（make ex-hole 调用）：python3 ex/judge_hole.py 文件.py 正确的.vvp 有错的.vvp

先看 event() 数得对不对，再把 block() 装进随机程序生成器，看新程序能不能抓住那颗有错的处理器。
"""
import importlib.util
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verif"))
from shrink import Unusable, compare, golden  # noqa: E402  它顺便把 tools/ 加进了查找路径
import rvasm  # noqa: E402
import rvcover  # noqa: E402
import rvgen  # noqa: E402

PROGRAMS = 20


def load(path: str):
    spec = importlib.util.spec_from_file_location("answer", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def truth(s) -> bool:
    return s.name in ("lb", "lh", "lw", "lbu", "lhu") and s.i.rd == s.i.rs1 != 0


class Extended(rvgen.Generator):
    """平常的生成器，再加一类指令：读者写的 block()。"""
    answer = None

    def _weights(self):
        return {**super()._weights(), "mine": 4}

    def mine(self) -> list[str]:
        return list(self.answer.block(self))


def main() -> None:
    answer, good, broken = load(sys.argv[1]), sys.argv[2], sys.argv[3]
    knobs = rvgen.Knobs()

    # ① event() 数得对不对：随便什么程序，每条指令都要和标准一致
    tests = [p for p in sorted((ROOT / "cpu/tests/hex/small/rv32ui").glob("*.hex")) if p.stem != "ma_data"]
    plain = [rvasm.assemble(rvgen.generate(s, knobs), 0).words for s in range(1, 101)]
    chase = rvasm.assemble((ROOT / "cpu/single/prog/list.s").read_text(encoding="utf-8"), 0).words
    for s in rvcover.steps(rvasm.assemble("        lw    zero, 64(zero)\n        ebreak\n", 0).words):
        if s.name == "lw" and answer.event(s):                 # 上面那些程序里没有这一种，单独问一句
            print("lw zero, 64(zero) 写的是 x0，等于没写，不算；event() 却说是")
            sys.exit("FAIL  hole：event() 数的不是漏测的那种情形")
    seen = {}
    for name, programs in (("链表程序", [chase]), ("41 个官方测试", tests), ("100 个随机程序", plain)):
        n = 0
        for p in programs:
            for s in rvcover.steps(p):
                if bool(answer.event(s)) != truth(s):
                    print(f"{name}里有一条 {rvcover.rvsim.disasm(s.r.insn)}，event() 说{'是' if answer.event(s) else '不是'}")
                    sys.exit("FAIL  hole：event() 数的不是漏测的那种情形")
                n += truth(s)
        seen[name] = n
    print("event() 对了。" + "，".join(f"{k} {v} 次" for k, v in seen.items()))

    # ② block() 装进生成器：程序要正常，情形要出现，正确的处理器要通过，有错的要被抓住
    Extended.answer = answer
    hits = caught = 0
    for seed in range(1, PROGRAMS + 1):
        lines = Extended(seed, knobs).program()
        try:
            words = golden(lines)
        except Unusable as e:
            sys.exit(f"FAIL  hole：种子 {seed} 的程序不正常：{e}")
        hits += sum(truth(s) for s in rvcover.steps(words))
        if report := compare(words, good, f"种子 {seed}"):
            sys.exit(f"{report}FAIL  hole：正确的处理器也没有通过，程序本身有问题")
        caught += bool(compare(words, broken, f"种子 {seed}"))
    print(f"加上 block() 以后，{PROGRAMS} 个随机程序里出现 {hits} 次，有错的处理器在其中 {caught} 个程序上被抓住")
    if hits < PROGRAMS:
        sys.exit("FAIL  hole：出现得太少")
    if caught < PROGRAMS // 2:
        sys.exit("FAIL  hole：多数程序还是抓不住它")
    print("PASS  hole：覆盖洞补上了")


if __name__ == "__main__":
    random.seed(1)
    main()
