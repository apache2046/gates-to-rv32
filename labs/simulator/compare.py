"""同一个电路，自己的仿真器跑一遍，Icarus 跑一遍，逐个时刻对波形。

    python3 -B compare.py ring           第一步的环形振荡器，对 ring.sv
    python3 -B compare.py mux            第二步的二选一，对 mux.sv
    python3 -B compare.py count          minisim 的计数器，对 count.sv
    python3 -B compare.py count nba      故意弄坏 minisim：<= 也当场写入。应当对不上
"""
import subprocess
import sys


def read_vcd(path):
    """读 VCD 文件里最外层的信号：{名字: {时刻: 值}}，值是整数、'x' 或 'z'。"""
    names, waves, depth, now = {}, {}, 0, 0
    with open(path) as f:
        for line in f:
            word = line.split()
            if not word:
                continue
            if word[0] in ("$scope", "$upscope"):
                depth += 1 if word[0] == "$scope" else -1
            elif word[0] == "$var" and depth == 1:          # $var reg 4 ! q [3:0] $end
                names[word[3]] = word[4]
                waves[word[4]] = {}
            elif word[0][0] == "#":                          # #25        时间走到 25
                now = int(word[0][1:])
            elif word[0][0] in "01xzb":                      # 1!  或  b0101 !
                bits, code = (word[0][1:], word[1]) if word[0][0] == "b" else (word[0][0], word[0][1:])
                if code in names:
                    waves[names[code]][now] = "x" if "x" in bits else "z" if "z" in bits else int(bits, 2)
    return waves


def settle(wave):
    """去掉“写了但没有变”的点，只留下真正的变化。"""
    out, last = {}, None
    for t in sorted(wave):
        value = wave[t] if isinstance(wave[t], int) else str(wave[t])
        if value != last:
            out[t] = last = value
    return out


def check(mine, ref, until=10**9):
    """两份波形逐点对比，打印每个信号的结论，返回（对不上的信号个数，比了多少个时刻）。"""
    bad, points = 0, set()
    for sig in mine:
        if sig not in ref:
            print(f"  {sig:<5} Icarus 的波形里没有这个信号")
            bad += 1
            continue
        a, b = settle(mine[sig]), settle(ref[sig])
        times = sorted(t for t in set(a) | set(b) if t <= until)
        points |= set(times)
        wrong = [t for t in times if a.get(t) != b.get(t)]
        note = "一致"
        if wrong:
            bad += 1
            t = wrong[0]
            note = f"{t} ns 起不一致：自己的变成 {a[t]}" if t in a else f"{t} ns 起不一致：自己的没有变"
            note += f"，Icarus 的变成 {b[t]}" if t in b else "，Icarus 的没有变"
        print(f"  {sig:<5} {len(b):>3} 个点  {note}")
    return bad, len(points)


def run_mini(name, broken):
    if name == "ring":
        import step1
        return {s.name: s.wave for s in step1.ring()}
    if name == "mux":
        import step2
        return {s.name: s.wave for s in step2.mux(quiet=True)}
    import count
    import minisim
    if broken == "nba":
        minisim.Signal.nba = minisim.Signal.set
    sim = count.build()
    sim.run(until=200)
    return {n: s.wave for n, s in sim.signals.items()}


def run_icarus(name):
    subprocess.run(["iverilog", "-g2012", "-s", f"tb_{name}", "-o", f"build/{name}.vvp", f"{name}.sv"], check=True)
    subprocess.run(["vvp", "-n", f"build/{name}.vvp"], check=True, stdout=subprocess.DEVNULL)
    return read_vcd(f"build/{name}.vcd")


def main():
    name, broken = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
    mine = run_mini(name, broken)
    bad, points = check(mine, run_icarus(name))
    if bad:
        print(f"FAIL  {name}：{bad} 个信号对不上")
        sys.exit(1)
    print(f"PASS  {name}：{len(mine)} 个信号，{points} 个有变化的时刻，全部一致")


if __name__ == "__main__":
    main()
