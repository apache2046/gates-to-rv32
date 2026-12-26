"""示波器和逻辑分析仪骗人的两种办法。

    python3 probe.py                     同一个沿，用 10 厘米的地线夹子看，用小弹簧看
    python3 probe.py --mm 150            地线长多少毫米
    python3 probe.py --ng 1              和 ngspice、和公式比
    python3 probe.py --alias 24          逻辑分析仪每秒采 24 M 次，看 25 MHz 的时钟
探头是一只小电容 C，地线是一段电感 L，两样串在一起就是一只会响的铃：f = 1 / (2π√(LC))。
"""
import math

from show import answer, option, table

V, EDGE, OUT = 3.3, 1e-9, 25.0                    # 被量的信号：3.3 V，1 ns 的沿，驱动器加电阻一共 25 Ω
CAP = 10e-12                                      # ×10 探头的输入电容，约 10 pF
PER_MM = 1e-9                                     # 一毫米导线大约 1 nH（LeCroy 说每英寸 20 nH，Keysight 说 25 nH）
SPRING = 10e-9                                    # 针尖旁边的小弹簧，10 – 20 nH（LeCroy）


def ring(ind, out=OUT, cap=CAP, edge=EDGE, end=40e-9, step=5e-12):
    """推一个沿进去，看探头那只电容上的电压。返回 [(秒, 信号本来, 屏幕上)]。"""
    i = v = 0.0
    rows = []
    for n in range(int(end / step) + 1):
        t = n * step
        src = V * min(t / edge, 1.0)
        if n % 10 == 0:
            rows.append((t, src, v))
        # 走半步，用半步处的斜率再走一整步（中点法）
        di, dv = (src - v - out * i) / ind, i / cap
        mid = V * min((t + step / 2) / edge, 1.0)
        im, vm = i + di * step / 2, v + dv * step / 2
        i, v = i + step * (mid - vm - out * im) / ind, v + step * im / cap
    return rows


def formula(ind, out=OUT, cap=CAP):
    """（铃声多少赫兹，一个陡直的沿过冲几成）"""
    w, z = 1 / math.sqrt(ind * cap), out / 2 * math.sqrt(cap / ind)
    return (w * math.sqrt(1 - z * z) / 2 / math.pi, math.exp(-math.pi * z / math.sqrt(1 - z * z))) if z < 1 else (0.0, 0.0)


def look(rows):
    """屏幕上读到的：最高几伏，之后最低几伏，铃声的频率（相邻两个峰的距离）。"""
    v = [r[2] for r in rows]
    tops = [k for k in range(1, len(v) - 1) if v[k - 1] < v[k] >= v[k + 1] and v[k] > V * 1.002]
    f = 1 / (rows[tops[1]][0] - rows[tops[0]][0]) if len(tops) > 1 else 0.0
    return max(v), min(v[tops[0]:]) if tops else V, f


def spice(ind):
    """同一个电路请 ngspice 算，没有装返回 None。"""
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path
    exe = shutil.which("ngspice")
    if not exe:
        return None
    text = f"""* probe
V1 a 0 PWL(0 0 {EDGE} {V})
R1 a b {OUT}
L1 b c {ind}
C1 c 0 {CAP}
.control
tran 5p 40n 0 5p
set wr_singlescale
wrdata out.txt v(a) v(c)
quit
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        Path(d, "t.sp").write_text(text, encoding="utf-8")
        subprocess.run([exe, "-b", "t.sp"], cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return [tuple(map(float, r.split())) for r in Path(d, "out.txt").read_text().splitlines()]


def alias(f, fs):
    """每秒采 fs 次，频率 f 的方波看上去是多少。"""
    return abs(f - round(f / fs) * fs)


def sampled(f, fs, count):
    """真的去采：第 n 次采样时，时钟是 0 还是 1。"""
    return [int((n * f / fs + 0.1) % 1 < 0.5) for n in range(count)]


def counted(bits, fs):
    """数一数采到的方波，一个周期平均几次采样。"""
    ups = [n for n in range(1, len(bits)) if bits[n] and not bits[n - 1]]
    return fs * (len(ups) - 1) / (ups[-1] - ups[0]) if len(ups) > 1 else 0.0


def main():
    if option("alias", 0):
        f = option("clock", 25.0)
        rows = [(fs, alias(f, fs), counted(sampled(f, fs, 4000), fs)) for fs in sorted({option("alias", 24.0), 50.0, 100.0, 200.0})]
        if not answer({"f": f, "rows": rows, "bits": sampled(f, option("alias", 24.0), 60)}):
            table((f"{f:g} MHz 的时钟", "公式说看到 MHz", "屏幕上数出来 MHz"), [(f"每秒采 {fs:g} M 次", f"{a:g}", f"{c:.2f}") for fs, a, c in rows])
        return
    ways = [(f"{option('mm', 100):.0f} mm 的地线夹子", option("mm", 100) * PER_MM), ("针尖旁边的小弹簧", SPRING)]
    out = []
    for name, ind in ways:
        rows = ring(ind)
        out.append((name, ind, *look(rows), formula(ind), rows))
    if answer({"rows": [[n, ind, hi, lo, f] for n, ind, hi, lo, f, _, _ in out], "waves": [[[t * 1e9, s, v] for t, s, v in r] for *_, r in out]}):
        return
    table(("地接在哪里", "电感 nH", "屏幕上最高 V", "跌回到 V", "铃声 MHz"),
          [(n, f"{ind * 1e9:.0f}", f"{hi:.2f}", f"{lo:.2f}", f"{f / 1e6:.0f}" if f else "–") for n, ind, hi, lo, f, _, _ in out])
    print(f"  两次量的是同一个沿：{V} V，{EDGE * 1e9:.0f} ns 升满，本来没有过冲")
    if option("ng", 0):
        for name, ind, hi, _, f, (say, over), _ in out:
            other = spice(ind)
            if other is None:
                print("SKIP  没有找到 ngspice，不做这个比较（装法见“模拟电路仿真”那一章）")
                break
            print(f"  {name}：ngspice 最高 {max(r[-1] for r in other):.3f} V，这里 {hi:.3f} V；公式说铃声 {say / 1e6:.0f} MHz，量出来 {f / 1e6:.0f}")


if __name__ == "__main__":
    main()
