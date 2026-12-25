"""练习 cover 的裁判：照着你的计划跑随机测试台，看 20 个仓是不是都碰到了。

    python3 -B judge_cover.py ex/cover.txt

计划里一行一个阶段：周期数 写% 读%。周期数写 0，表示复位一个周期。# 后面是注释。
总共不超过 150 个周期；换 5 个种子都要全部碰到，免得是靠运气。
"""
import re
import subprocess
import sys

LIMIT, SEEDS = 150, 5


def main():
    phases = []
    for no, line in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
        words = line.split("#")[0].split()
        if not words:
            continue
        if len(words) != 3 or not all(w.isdigit() for w in words) or max(int(w) for w in words[1:]) > 100:
            print(f"FAIL  cover：第 {no} 行看不懂：{line.strip()!r}，应当是三个数：周期数 写% 读%")
            return 1
        phases.append([int(w) for w in words])
    total = sum(max(1, p[0]) for p in phases)
    print(f"  计划有 {len(phases)} 个阶段，一共 {total} 个周期")
    if total > LIMIT:
        print(f"FAIL  cover：超过了 {LIMIT} 个周期")
        return 1
    open("build/cover.txt", "w").write("".join(f"{a} {b} {c}\n" for a, b, c in phases))
    subprocess.run(["iverilog", "-g2012", "-s", "tb_random", "-o", "build/cover.vvp", "fifo.sv", "fifo_cov.sv", "tb_random.sv"], check=True)
    missing = {}
    for seed in range(1, SEEDS + 1):
        out = subprocess.run(["vvp", "-n", "build/cover.vvp", f"+seed={seed}", "+plan=build/cover.txt", "+cov"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE).stdout.decode("utf-8")
        if "PASS" not in out:
            print(out)
            print("FAIL  cover：测试台没有跑完")
            return 1
        for name in re.findall(r"^ +0 +-  (.+?) +←", out, re.M):
            missing.setdefault(name, []).append(seed)
    for name, seeds in missing.items():
        print(f"  ✗ {name}：" + ("每个种子都没有碰到" if len(seeds) == SEEDS else f"种子 {'、'.join(map(str, seeds))} 没有碰到"))
    if missing:
        print(f"FAIL  cover：还有 {len(missing)} 个仓不是每次都能碰到")
        return 1
    print(f"PASS  cover：{SEEDS} 个种子，20 个仓每次都全部碰到")
    return 0


if __name__ == "__main__":
    sys.exit(main())
