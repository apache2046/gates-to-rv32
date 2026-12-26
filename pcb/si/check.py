"""make check：每个实验的结论各抽查一项，并确认 bugs/ 里弄坏的零件确实会被看出来。

    python3 check.py                  全部
    python3 check.py --bug 名字       换上弄坏的零件，只查几个仿真器；这时应当失败
"""
import math
import subprocess
import sys

import bounce
import decap
import edge
import emit
import eye
import field
import ground
import line
import net
import ng
import pair
import plane
import sck
import slot
import xtalk
import z0
from show import HERE, plant, rows

bad = 0


def expect(good, what):
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def simulators():
    """几个仿真器自己：和手算、精确解、别人发表的数对。"""
    for rs, rl in ((20.0, float("inf")), (90.0, 25.0), (50.0, 50.0)):
        sim = bounce.simulate(rs, 50.0, rl, 8)
        gap = max(abs(sim[("源端", "线尾")[here]][round((k + 0.5) * bounce.TD / line.DT)] - v)
                  for k, here, _, v in bounce.by_hand(rs, 50.0, rl, 8))
        expect(gap < 1e-9, f"传输线：驱动器 {rs:g} Ω、线尾{'开路' if rl > 1e9 else f' {rl:g} Ω'}，八次反弹和手算最多差 {gap:.0e} V")
    miss = max(abs(z0.buried(r, 1.0, 4.4) / z0.exact(r, 1.0, 4.4) - 1) for r in (0.1, 1.0, 3.0))
    expect(miss < 0.003, f"场求解器：内层薄片和精确解最多差 {100 * miss:.2f} %")
    for w, paper in ((3.3, 30.09), (1.5, 50.63), (0.45, 89.63)):
        z = field.one(w, 0.794, 0.035, 4.2)[0]
        expect(abs(z - paper) < 0.1, f"场求解器：外层 {w} mm，{z:.2f} Ω；Polar 1999 年发表的数值解 {paper}")
    board = plane.Plane(ground.NX, ground.NY, 1.5e-3)
    cut = ground.cut(board.solve(ground.U, plane.INF))
    worst = max(abs(abs(cut[ground.ROW - d]) / ground.johnson(d, 1.5) - 1) for d in (0, 1, 2, 3, 5))
    expect(worst < 0.03, f"平面：离走线 5 mm 以内，快电流的分布和公式最多差 {100 * worst:.1f} %")
    expect(abs(abs(sum(cut)) - 1) < 1e-6, "平面：切一刀，回来的电流加起来正好等于走线里的")
    more = slot.cross(20).henry() - slot.cross(0).henry()
    k = 1 / 30                                    # 缝两边各有 14.5 mm 宽的铜：两条并排的带子，有公式
    strips = 4e-7 * math.pi * (math.pi / 2) / math.log(4 / k) * 20e-3
    expect(abs(more / strips - 1) < 0.1, f"平面：20 mm 的缝多出 {more * 1e9:.1f} nH，两条带子的公式说 {strips * 1e9:.1f}")
    x = abs(decap.capacitor("100n", decap.NEAR, 1e8))
    expect(abs(x / 0.964 - 1) < 0.01, f"去耦：100 nF 装上以后，100 MHz 上 {x:.3f} Ω，手算 0.964")
    left = [c["label"] for c in decap.CAPS.values() if decap.capacitor(c["name"], decap.NEAR, 1e8).imag < 0]
    expect(left == ["1 nF 0603"], f"去耦：装上以后到了 100 MHz，还是电容的只有 {'、'.join(left)}，别的都已经是电感")


def deck(tree, driver, series):
    """同一棵树写成 ngspice 的网表；返回元件，和 PSRAM 那个节点的名字。"""
    names = {}

    def node(x):
        return names.setdefault(x, f"n{len(names)}")
    out = [f"V1 s 0 PWL(0 0 {driver['edge']}n {sck.V})", f"R1 s {node(tree[0][0])} {driver['r'] + series}", f"V2 up 0 {sck.V}"]
    out += [f"T{k} {node(a)} 0 {node(b)} 0 Z0={sck.Z0} TD={max(mm * sck.PS, 1)}p" for k, (a, b, mm) in enumerate(tree)]
    out += [f"C{ref} {node(ref)} 0 {net.PINS[ref]['usual']}p" for ref in list(names) if ref in net.PINS and net.PINS[ref]["usual"]]
    out += [f"RP{ref} up {node(ref)} {net.ohms(ref)}" for ref in list(names)[1:] if ref.startswith("R")]
    return out, f"v({node(sck.PSRAM)})"


def experiments():
    """正文里讲到的结论。"""
    full, sixth = edge.overshoot(20.0, 1 / 2), edge.overshoot(20.0, 1 / 6)
    expect(abs(edge.overshoot(20.0, 2.0) - full) < 1e-9 and sixth < full / 3, "边沿：线长过了边沿长的一半，过冲不再变大")
    lead, r50, tree = net.sck()
    far = {tree[0][0]: 0.0}
    for a, b, mm in tree:
        far[b] = far[a] + mm
    miss = max(abs(far[ref] - net.far("QSPI_SCK", ref)) for ref in far if ref in net.PINS)
    copper = net.read("stats.json")["per_net"]["QSPI_SCK"]["mm"]
    expect(miss < 0.02 and abs(sum(mm for *_, mm in tree) - copper) < 0.02,
           f"板子：SCK 收成一棵树，一共 {copper:.1f} mm，到每只脚的距离都和板子自己的统计一样")
    fast, slow, chip = rows("drivers.csv")
    expect(not sck.judge(net.sck("first")[2], fast, 0.0)[2], "SCK：第一次布好的板子不合格")
    expect(all(sck.judge(tree, d, r50, load)[2] for d in (fast, slow) for load in ("usual", "light", "heavy")),
           f"SCK：R50 = {r50:g} Ω，两组 FPGA 模型、三种电容都合格")
    expect(sck.judge(tree, chip, 0.0)[2] and not sck.judge(tree, chip, r50)[2], f"SCK：自己的芯片要 0 Ω，{r50:g} Ω 不合格")
    s = plane.Plane(ground.NX, ground.NY, 1.5e-3).solve(ground.U, 0)
    under = abs(sum(ground.cut(s)[ground.ROW - 4:ground.ROW + 5]))
    expect(under < 0.2, f"回流：直流只有 {100 * under:.0f} % 走在走线下面")
    v = 10 ** (emit.field(100e6, 4e-4, 10e-3) / 20)
    expect(abs(v / 351 - 1) < 0.01, f"辐射：TI 的例子（4 cm²、10 mA、100 MHz、3 m）算出来 {v:.0f} µV/m，TI 说 351")
    who = emit.pairs(r50)
    for d, r in (who[0], who[-1]):
        got = emit.spectrum(tree, d, r, emit.areas(lead, tree))
        whole, split = emit.worst(got, 2)[0], emit.worst(got, 3)[0]
        expect(whole < -6 and split > 6, f"辐射：{d['label']}推，SCK {d['mhz']:g} MHz："
               f"平面完整，离限值还有 {-whole:.1f} dB；切一道缝，超过 {split:.1f} dB")
    twice = [emit.worst(emit.spectrum(tree, dict(fast, mhz=m), r50, emit.areas(lead, tree)), 2)[0] for m in (12.5, 25)]
    louder = twice[1] - twice[0]                  # 理论上 6 dB；两种时钟的谐波不在同样的频率上，会差一点
    expect(4.5 < louder < 7.5, f"辐射：别的不变，时钟快一倍，吵 {louder:.1f} dB")
    modes = field.two(xtalk.W, 0.70, xtalk.H, xtalk.T, xtalk.ER)
    (ze, _), (zo, _) = modes
    near = xtalk.peak(xtalk.noise(modes)[0])
    expect(abs(near / ((ze - zo) / (ze + zo) / 2) - 1) < 0.05, f"串扰：近端 {100 * near:.2f} %，公式 {50 * (ze - zo) / (ze + zo):.2f} %")
    expect(abs(pair.shape(0.30, 0.20, pair.H, pair.ER)[0] - 93) < 1, "差分对：0.30 / 0.20 mm 是 93 Ω")
    bits = [1, -1, -1, 1, 1, 1, -1, 1] * 4
    clear = eye.opening(eye.travel(eye.send(bits), 8e9, 100, lambda f: (0.0, 0.0)), bits)[0]
    expect(abs(clear - 2) < 1e-9, "眼图：没有损耗，眼睛全张开")
    four, more, mixed = (abs(decap.network(decap.SETS[k][1], 1e8)) for k in (1, 3, 4))
    expect(more < four < mixed / 2, f"去耦：100 MHz 上，4 只 100 nF 是 {four:.3f} Ω；"
           f"再加 4 只一样的，{more:.3f}；换成再加 4 只 1 nF，反而 {mixed:.3f}")
    if ng.run(["V1 a 0 1", "R1 a 0 1"], "op", ["v(a)"]) is None:
        print(ng.MISSING)
        return
    parts = decap.SETS[1][1]
    worst = max(abs(complex(a, b) / decap.network(parts, f) - 1) for f, a, b in decap.spice(parts))
    expect(worst < 1e-4, "去耦：和 ngspice 的交流分析一致")
    parts, probe = deck(tree, fast, r50)
    theirs = ng.run(parts, "tran 1p 6n 0 1p", [probe])
    ts, v = line.run(sck.build(tree, fast, r50), 6e-9)
    gap = max(abs(ng.at(theirs, t) - y) for t, y in zip(ts[1::10], v[sck.PSRAM][1::10]))
    expect(gap < 0.03, f"SCK：整棵树和 ngspice 最多差 {gap * 1e3:.0f} mV")


def main():
    if plant(line, field, plane, decap):
        simulators()
    else:
        simulators()
        experiments()
        for bug in sorted((HERE / "bugs").glob("*.py")):
            r = subprocess.run([sys.executable, "-B", "check.py", "--bug", bug.stem], cwd=HERE,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            first = next((t[6:] for t in r.stdout.splitlines() if t.startswith("FAIL")), "")
            expect(r.returncode == 1 and first, f"bugs/{bug.name} 被抓住了（{first}）" if first
                   else f"bugs/{bug.name} 没有被发现：\n{r.stdout}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
