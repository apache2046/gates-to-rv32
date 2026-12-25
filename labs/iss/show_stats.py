"""用 stats.py 统计一个程序执行了哪些指令，打印出来。

    python3 show_stats.py ../isa/fact.s --from sol       .s 先汇编；也可以给 .hex。加 --json 输出给画图脚本用
"""
import json
import sys
from pathlib import Path

from check import HERE, Build, Todo, rvasm, rvsim

GROUPS = [("运算", rvsim.REGS + rvsim.IMMS + rvsim.SHIFTS + ["lui", "auipc"]), ("取数", rvsim.LOADS), ("存数", rvsim.STORES), ("条件分支", rvsim.BRANCHES),
          ("jal、jalr", ["jal", "jalr"]), ("其他", ["fence", "ecall", "ebreak"])]
args = sys.argv[1:]
path = Path(args[0])
m = Build(HERE / (args[args.index("--from") + 1] if "--from" in args else "ex"), 0, more="stats").m
words = rvasm.assemble(path.read_text(encoding="utf-8")).words if path.suffix == ".s" else rvsim.read_hex(path)
s, sim = m.Stats(), rvsim.Sim()
sim.load_words(words)
try:
    n = sim.run(5_000_000, s.on_retire)
    shares = [(name, s.share(group)) for name, group in GROUPS]
except Todo as e:
    sys.exit(f"{e} 还没有写：先做完练习 stats，或者加上 SOL=1 看参考答案")
if "--json" in args:
    print(json.dumps({"count": n, "shares": shares, "forward": s.forward, "backward": s.backward}, ensure_ascii=False))
    sys.exit()
print(f"{path.name}：执行了 {n} 条指令")
for name, v in shares:
    print(f"  {v:5.1f}%  {'█' * round(v / 2)}{' ' if v >= 1 else ''}{name}")
for name, (total, jumped) in (("往前", s.forward), ("往回", s.backward)):
    print(f"{name}的分支 {total} 次" + (f"，跳了 {jumped} 次（{100 * jumped / total:.0f}%）" if total else ""))
top = sorted(s.count.items(), key=lambda t: -t[1])[:5]
print("最常见的五种：" + "，".join(f"{k} {v}" for k, v in top))
