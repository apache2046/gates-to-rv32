"""把一次失败缩短：从一百多个周期的激励里，挑出缺一不可的那几十个。

    python3 -B shrink.py bugs/fifo_lap.sv 16 +mix +seed=1
    python3 -B shrink.py bugs/fifo_lap.sv 4 +mix +seed=1        电路也改小：深度换成 4

做法：1. 带 +log 跑一遍，把每个周期给了什么记进文件，直到出错为止。
      2. 删掉一段再用 +replay 重放。还是错，就真的删掉；不错了，就放回去。段长从一半开始，逐次减半，直到一次只删一个周期。
      3. 剩下的周期里，再试着把“写”和“读”一个一个去掉。2、3 两步来回做，直到再也去不掉任何东西。
      4. 最后把数据换成好认的 01、02、03……
"""
import re
import subprocess
import sys
from pathlib import Path

SIM = Path("build/shrink.vvp")
TAPE = Path("build/shrink.txt")
tries = 0
passes = []                                 # 每一轮之后还剩几个周期，给人看的


def vvp(*plus):
    p = subprocess.run(["vvp", "-n", str(SIM), *plus], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
    m = re.search(r"FAIL  .*", p.stdout.decode("utf-8", "replace"))
    return m[0] if m else ""


def fails(steps):
    """照着 steps 重放一遍，返回报错的那一行；没有错返回空串。"""
    global tries
    tries += 1
    TAPE.write_text("".join(" ".join(s) + "\n" for s in steps), encoding="ascii")
    return vvp(f"+replay={TAPE}", "+n=1000000")


def drop_chunks(steps):
    size = len(steps) // 2
    while size:
        i = 0
        while i < len(steps):
            shorter = steps[:i] + steps[i + size:]
            if fails(shorter):
                steps = shorter             # 删掉也还是错：这一段和错误无关
            else:
                i += size                   # 删了就不错了：留着，去试下一段
        passes.append(f"{size} 个一删，剩 {len(steps)}")
        size //= 2
    return steps


def simplify(steps):
    for i in range(len(steps)):
        for field in (1, 3):                # 第 1 项是 in_valid，第 3 项是 out_ready
            if steps[i][field] == "1":
                trial = [list(s) for s in steps]
                trial[i][field] = "0"
                if fails(trial):
                    steps = trial
    return steps


def renumber(steps):
    trial, no = [list(s) for s in steps], 0
    for s in trial:
        no += s[1] == "1"
        s[2] = f"{no if s[1] == '1' else 0:02x}"
    return trial if fails(trial) else steps


def show(steps):
    names = {("0", "0"): "不动", ("1", "0"): "只写", ("0", "1"): "只读", ("1", "1"): "又写又读"}
    i = 0
    while i < len(steps):
        j = i
        while j < len(steps) and (steps[j][1], steps[j][3]) == (steps[i][1], steps[i][3]):
            j += 1
        span = f"{i + 1}" if j == i + 1 else f"{i + 1} – {j}"
        print(f"  第 {span} 个周期：{names[steps[i][1], steps[i][3]]}")
        i = j


def main():
    dut, depth, plus = sys.argv[1], sys.argv[2], sys.argv[3:]
    subprocess.run(["iverilog", "-g2012", f"-Ptb_random.DEPTH={depth}", "-s", "tb_random", "-o", str(SIM), dut, "fifo_cov.sv", "tb_random.sv"], check=True)
    why = vvp(f"+log={TAPE}", *plus)
    if not why:
        sys.exit(f"{dut} 在 {' '.join(plus)} 下没有出错，没有东西可以缩短")
    steps = [line.split() for line in TAPE.read_text(encoding="ascii").splitlines()]
    print(f"深度 {depth}，原来 {len(steps)} 个周期，{why}")
    before = None
    while steps != before:
        before = steps
        steps = simplify(drop_chunks(steps))
    steps = renumber(steps)
    why = fails(steps)
    first = passes[:next(i for i, p in enumerate(passes) if p.startswith("1 个")) + 1]
    print("第一轮：" + "；".join(first))
    print(f"缩短到 {len(steps)} 个周期，试了 {tries} 次，{why}")
    show(steps)
    print(f"激励留在 {TAPE}")


if __name__ == "__main__":
    main()
