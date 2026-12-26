"""同一块板，请 ngspice 也解一遍，看每个节点差多少。元件的公式相同，解方程的程序不同：对得上，说明 circuit.py 没有解错。

    python3 ng.py            小板和大板，好的和几种坏的
没有装 ngspice 就说一句话跳过。模型本身对不对，这里看不出来，要靠数据手册和手算（check.py）。
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

import board
import faults
import pick
from bench import Bench
from circuit import DIODES, Diode, Law, Load, Ohm
from show import answer, table

MISSING = "SKIP  没有找到 ngspice，不做这个比较（装法见“模拟电路仿真”那一章）"
FUNCS = """.func s3(x) {x*x*(3-2*x)}
.func ramp(v,lo,hi) {s3(min(max((v-lo)/(hi-lo),0),1))}
.func above(x) {(x+sqrt(x*x+1e-8))/2}"""


def formula(e):
    """circuit.py 里的那几条定律，照抄成 ngspice 的写法。n(1) 是第一个节点。"""
    name = e.law.__qualname__.split(".")[0]
    c = dict(zip(e.law.__code__.co_freevars, (x.cell_contents for x in e.law.__closure__)))
    v = [f"v(n{k})" for k in e.nodes]
    if name == "regulator":
        vin, vout, gnd, en = v
        return f"above(min(min(({c['volts']}-{vout}+{gnd})*20,({vin}-{vout})/{c['drop']}),{c['limit']}))*ramp(min({vin},{en})-{gnd},1.2,1.4)"
    if name == "switch":
        vin, vout, on, gnd = v
        return f"({vin}-{vout})/{c['ohms']}*ramp({on}-{gnd},0.35,1.0)"
    if name == "push":
        vcc, pin, gnd = v
        return f"({vcc}-{pin})/{c['ohms']}*ramp({vcc}-{gnd},{c['low']},{c['low'] + 0.5})"
    if name == "pull":
        pin, gnd, vcc = v
        return f"({pin}-{gnd})/{c['ohms']}*ramp({vcc}-{gnd},{c['low']},{c['low'] + 0.5})"
    if name == "middle":
        vcc, pin, gnd = v
        return f"(({vcc}+{gnd})/2-{pin})/{c['ohms']}*ramp({vcc}-{gnd},{c['low']},{c['low'] + 0.5})"
    if name == "fet":                                                        # 这些板上，不通的管子算出来是 0，通的用电阻代替
        d, s, g = v
        on = e.law(*(e.at[k] for k in e.nodes))
        return f"({d}-{s})/{(e.at[e.nodes[0]] - e.at[e.nodes[1]]) / on}" if abs(on) > 1e-9 else "0"
    raise KeyError(name)


def deck(t):
    """测试台上的全部元件写成一份网表。电源的电压用它最后停在的那个数：限流也就不用再写一遍。"""
    out = ["* bench", FUNCS] + [f".model {k} D(IS={i} N={n} RS={r})" for k, (i, n, r) in DIODES.items()]
    for k, (_, e) in enumerate(t.live):
        if isinstance(e, Law):
            e.at = t.v
            out.append(f"B{k} n{e.a} n{e.b} I={formula(e)}")
        elif e.a == e.b:
            continue
        elif isinstance(e, Ohm):
            out.append(f"R{k} n{e.a} n{e.b} {1 / e.g:.9g}")
        elif isinstance(e, Diode):
            kind = next(name for name, d in DIODES.items() if d[0] == e.isat and d[2] == e.r)
            out.append(f"D{k} n{e.a} n{e.b} {kind}")
        elif isinstance(e, Load):
            out.append(f"B{k} n{e.a} n{e.b} I={e.g}*max(v(n{e.a})-v(n{e.b})-{e.v0},0)")
    a, b = t.feed
    out += [f"Rleak{k} n{k} 0 1e7" for k in range(1, len(t.index))] + ["Rref n0 0 1e-3"]
    out += [f"Vsupply n{a} n{b} {t.v[a] - t.v[b]:.12g}"]
    guess = " ".join(f"v(n{k})={x:.4f}" for k, x in enumerate(t.v))
    out += [f".nodeset {guess}", ".options temp=26.85 reltol=1e-6 abstol=1e-12 vntol=1e-9 gmin=1e-15", ".control", "op", "set wr_singlescale",
            "wrdata out.txt " + " ".join(f"v(n{k})" for k in range(len(t.index))), "quit", ".endc", ".end", ""]
    return "\n".join(out)


def ask(text):
    exe = shutil.which("ngspice")
    if not exe:
        return None
    with tempfile.TemporaryDirectory() as d:
        Path(d, "t.sp").write_text(text, encoding="utf-8")
        p = subprocess.run([exe, "-b", "t.sp"], cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        f = Path(d, "out.txt")
        if not f.exists():
            raise SystemExit(p.stdout.decode(errors="replace")[-1500:])
        return [float(x) for x in f.read_text().split()[1:]]


def compare(name, n):
    """第 n 号板通电（小板再按五下），两个程序的电压最多差多少毫伏。"""
    b = board.load(name)
    every = faults.everything(b)
    t = Bench(b, every[pick.which(b, every, n)] if n else None).on()
    if name == "count4":
        for _ in range(5):
            t.press("SW1").release("SW1")
    other = ask(deck(t))
    if other is None:
        return None
    far = [abs(x - y) for x, y in zip(t.v, other)]
    worst = max(range(len(far)), key=lambda k: far[k])
    return name, n, len(far), t.amps(), 1000 * far[worst], next(k for k, i in t.index.items() if i == worst)


def main():
    rows = []
    for name, n in [("count4", n) for n in (0, 2, 4, 5, 7)] + [("g1", n) for n in (0, 1, 2, 3, 6, 7)]:
        got = compare(name, n)
        if got is None:
            print(MISSING)
            return
        rows.append(got)
    if not answer(rows):
        table(("板", "几号", "几个节点", "电源 mA", "最多差 mV", "差在哪个节点"),
              [(a, "好的" if not n else n, k, f"{1000 * i:.1f}", f"{d:.3f}", w) for a, n, k, i, d, w in rows], left=(0, 5))


if __name__ == "__main__":
    main()
