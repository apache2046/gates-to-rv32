"""为什么不能抓一把随机数当程序（make junk 调用）。全部在模拟器上做，不需要 RTL。

  ① 随机抓一百万个 32 位数，有多少个是合法的 RV32I 指令
  ② 存储器里全是随机数，从 0 开始执行，走几条就停，因为什么停
  ③ 每个字都换成合法的指令，寄存器编号和立即数仍然随机，又能走几条
用法：python3 verif/junk.py [--json] [--words N] [--runs N]
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import rvsim  # noqa: E402

sim0 = rvsim.Sim("small")
OPCODES = [0x33, 0x13, 0x03, 0x23, 0x63, 0x6F, 0x67, 0x37, 0x17, 0x0F]      # RV32I 用到的 opcode，ebreak 所在的那一种除外


def legal(w: int) -> bool:
    i = rvsim.decode(w)
    return i is not None and sim0.supports(i)


def legal_word(rng: random.Random) -> int:
    """先挑一种 opcode，其余 25 位随机，直到碰上一条合法的。"""
    while True:
        w = rng.getrandbits(25) << 7 | rng.choice(OPCODES)
        if legal(w):
            return w


def fate(words: list[int], limit: int) -> tuple[int, str]:
    """执行一段“程序”，返回（完整执行了几条，因为什么停下）。"""
    s = rvsim.Sim("small")
    s.load_words(words)
    try:
        while not s.done and s.count < limit:
            s.step()
    except rvsim.SimError as e:
        text = str(e)
        why = next((zh for key, zh in (("非法指令", "非法指令"), ("地址没有对齐", "地址没有对齐"), ("未对齐", "地址没有对齐"), ("没有对齐", "地址没有对齐"),
                                       ("访问", "访问了不存在的地址"), ("取指", "跳到了不存在的地址")) if key in text), text.split("：")[-1])
        return s.count, why
    return s.count, "自己停机" if s.done else "一直在转圈"


def median(v: list[int]) -> int:
    return sorted(v)[len(v) // 2]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--words", type=int, default=1_000_000)
    ap.add_argument("--runs", type=int, default=500)
    a = ap.parse_args()
    rng = random.Random(1)
    share = sum(legal(rng.getrandbits(32)) for _ in range(a.words)) / a.words
    kinds = {}
    for name, word in (("随机数", lambda: rng.getrandbits(32)), ("合法的指令，操作数随机", lambda: legal_word(rng))):
        got = [fate([word() for _ in range(1024)], 5000) for _ in range(a.runs)]
        kinds[name] = {"steps": [n for n, _ in got], "why": dict(Counter(w for _, w in got).most_common())}
    if a.json:
        print(json.dumps({"share": share, "kinds": kinds}, ensure_ascii=False))
        return
    print(f"随机的 32 位数里，合法的 RV32I 指令占 {100 * share:.1f}%")
    for name, r in kinds.items():
        print(f"{name}：{len(r['steps'])} 段“程序”，一半以上执行不到 {median(r['steps']) + 1} 条就停了，最长的一段 {max(r['steps'])} 条")
        for why, n in r["why"].items():
            print(f"      {n:4d} 段  {why}")


if __name__ == "__main__":
    main()
