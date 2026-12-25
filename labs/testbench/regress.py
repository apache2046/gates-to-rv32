"""回归：同一个测试台，换很多个种子并行跑。失败的归档，并给出一条能原样重现它的命令。

    python3 -B regress.py fifo.sv 40 +mix +flags +reset
    python3 -B regress.py bugs/fifo_lap.sv 40 +mix +n=300
"""
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from mutlib import limited

LIMIT = 60                                  # 每次仿真最多用多少秒 CPU 时间


def one(sim, seed, plus):
    rc, out = limited(["vvp", "-n", str(sim), f"+seed={seed}", "+cov", *plus], LIMIT)
    ok = rc == 0 and "PASS" in out
    if rc < 0:
        out += f"\nFAIL  超时：用完了 {LIMIT} 秒 CPU 时间，被停掉了"
    hit = {name.strip() for n, name in re.findall(r"^ +(\d+) +\d+  (.+)$", out, re.M) if int(n)}
    return seed, ok, out, hit


def main():
    dut, seeds, plus = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    name = Path(dut).stem
    sim, folder = Path(f"build/regress_{name}.vvp"), Path("build/regress") / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    subprocess.run(["iverilog", "-g2012", "-s", "tb_random", "-o", str(sim), dut, "fifo_cov.sv", "tb_random.sv"], check=True)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda s: one(sim, s, plus), range(1, seeds + 1)))
    bad = [r for r in results if not r[1]]
    union = set().union(*(r[3] for r in results))
    for seed, _, out, _ in bad:
        (folder / f"seed{seed}.log").write_text(out, encoding="utf-8")          # 归档：完整的输出
    for seed, _, out, _ in bad[:3]:
        why = re.search(r"FAIL  .*", out)
        print(f"  种子 {seed:>3}  {why[0] if why else '没有说 PASS'}")
    if len(bad) > 3:
        print(f"  …… 还有 {len(bad) - 3} 个")
    print(f"{name}：{seeds} 个种子，{len(bad)} 个失败；合起来碰到过 {len(union)} 个仓")
    if bad:
        print(f"日志在 {folder}/，重现第一个：make random DUT={dut} PLUS=\"{' '.join([*plus, f'+seed={bad[0][0]}'])} +wave\"")
        sys.exit(1)
    print("PASS  回归")


if __name__ == "__main__":
    main()
