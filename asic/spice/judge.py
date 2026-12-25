#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项都先打印量到的数，再说合不合格；全部合格最后一行是 PASS。
"""
from __future__ import annotations

import itertools
import re
import sys
from pathlib import Path

import sram
from spicelib import HERE, deck, lookup, run, table
from xyplot import si

AMP = si("A")

ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= good
    print(("  ok    " if good else "  不对  ") + text)


def body(name: str, folder: str) -> tuple[str, str]:
    """练习文件的内容（去掉注释），和去掉注释之后的小写文本。"""
    text = (HERE / folder / name).read_text(encoding="utf-8")
    lines = [t for t in text.splitlines() if not t.startswith("*")]
    return "\n".join(lines), "\n".join(lines).lower()


def count(text: str, kind: str) -> int:
    return len(re.findall(rf"^x\S+ .*{kind}", text, re.M))


def truth(sub: str, net: str, pins: str, fn) -> None:
    """给一个门加上全部输入组合，看输出电压和静态电流（电源脚流出来的）。"""
    ctl, combos = [], list(itertools.product((0, 1), repeat=len(pins)))
    for c in combos:
        ctl += [f"alter v{p} = {1.8 * v}" for p, v in zip(pins, c)] + ["op", "let isup = abs(i(vdd))", 'echo "ROW $&v(y) $&isup"']
    r = run(deck(net, *(f"v{p} {p} 0 0" for p in pins), f"x1 {' '.join(pins)} y vdd {sub}", control=["option gmin=1e-15 abstol=1e-16 reltol=1e-4", *ctl]), f"ex_{sub}").rows("ROW")
    for c, (y, i) in zip(combos, r):
        name, want = " ".join(f"{p}={v}" for p, v in zip(pins, c)), 1.8 * fn(*c)
        verdict(abs(y - want) < 0.05 and i < 1e-9, f"{name}：输出 {abs(y):.2f} V（应当 {want:.1f}），电源静态电流 {AMP(i)}（应当小于 1 nA）")


def aoi21(folder: str) -> None:
    net, low = body("aoi21.spice", folder)
    verdict(count(low, "nfet") == 3 and count(low, "pfet") == 3, f"N 管 {count(low, 'nfet')} 只，P 管 {count(low, 'pfet')} 只，应当各三只")
    truth("aoi21", net, "abc", lambda a, b, c: int(not ((a and b) or c)))


def bulk(folder: str) -> None:
    net, _ = body("bulk.spice", folder)
    truth("mynand", net, "ab", lambda a, b: int(not (a and b)))


def measure(folder: str) -> None:
    text = (HERE / folder / "measure.sp").read_text(encoding="utf-8")
    r = run(text, "ex_measure", may_miss=True).meas
    want = {"tpd_fall": 60.3, "tpd_rise": 93.9, "tr_fall": 46.1, "tr_rise": 91.7}
    lib = {"tpd_fall": "cell_fall", "tpd_rise": "cell_rise", "tr_fall": "fall_transition", "tr_rise": "rise_transition"}
    for k, v in want.items():
        got = 1e12 * r.get(k, float("nan"))
        book = 1000 * lookup(table("inv_1", "Y", "A", lib[k]), 0.0531329, 0.00952062)
        verdict(abs(got - v) < 1.0, f"{k:<9} 量出来 {got:6.1f} ps，库里是 {book:.1f} ps")


def vm(folder: str) -> None:
    net, low = body("vm.spice", folder)
    wp = float(re.search(r"wp\s*=\s*([\d.]+)", low)[1])
    r = run(deck(net, "vin a 0 0", "x1 a y vdd myinv", control=["dc vin 0 1.8 0.002", "meas dc vsw find v(a) when v(y)=v(a)"]), "ex_vm").meas["vsw"]
    verdict(0.42 <= wp <= 5, f"P 管宽 {wp:g} µm")
    verdict(abs(r - 0.9) <= 0.005, f"翻转点 {r:.3f} V，要落在 0.895 – 0.905 V")
    from sizing import speed
    now, one = speed(wp), speed(1.0)
    print(f"  顺便量了 FO4：{now['fo4']:.1f} ps（上升 {now['rise']:.1f}，下降 {now['fall']:.1f}）；P 管 1.0 µm 时是 {one['fo4']:.1f} ps")


def driver(folder: str) -> None:
    net, low = body("driver.spice", folder)
    cells = re.findall(r"^x\S+\s+0\s+vdd\s+(\S+)\s+vdd\s+(\S+)\s+0\s+sky130_fd_sc_hd__inv_(\d)", low, re.M)
    first = [s for i, _, s in cells if i == "a"]
    verdict(first == ["1"], f"接在输入 a 上的：{'、'.join('inv_' + s for s in first) or '没有'}，应当只有一个 inv_1")
    r = run(deck(net, "vin a 0 pulse(0 1.8 0.1n 88.3p 88.3p 3n 12n)", "x1 a y vdd driver", "cl y 0 200f",
                 control=["tran 1p 7n", "let up = -1", "let dn = -1", "meas tran up trig v(a) val=0.9 rise=1 targ v(y) val=0.9 rise=1", "meas tran dn trig v(a) val=0.9 fall=1 targ v(y) val=0.9 fall=1",
                          "meas tran hi find v(y) at=3n", 'echo "ROW $&up $&dn $&hi"']), "ex_driver", may_miss=True).rows("ROW")[0]
    verdict(r[2] > 1.7, "a 为 1 时 y 也是 1" if r[2] > 1.7 else "a 为 1 时 y 是 0：反相了，级数要是偶数")
    worst = 1e12 * max(r[0], r[1])
    verdict(0 < worst <= 320, f"{len(cells)} 个反相器，上升 {1e12 * r[0]:.0f} ps，下降 {1e12 * r[1]:.0f} ps，较慢的一个要在 320 ps 以内")


def bitcell(folder: str) -> None:
    text = (HERE / folder / "bitcell.txt").read_text(encoding="utf-8")
    size = {k: float(v) for k, v in re.findall(r"^(pd|pg|pu)\s*=\s*([\d.]+)", text, re.M)}
    total = sum(size.values())
    verdict(len(size) == 3 and all(0.36 <= v <= 2 for v in size.values()) and total <= 1.65 + 1e-9, f"下拉 {size['pd']:g}，传输 {size['pg']:g}，上拉 {size['pu']:g}，合计 {total:.2f} µm，不能超过 1.65")
    s = 1000 * sram.butterfly(1.8, size)["read"]["snm"]
    verdict(s >= 400, f"读噪声容限 {s:.0f} mV，至少 400 mV")
    m = sram.write_margin(size)
    verdict(m >= 0.68, f"位线停在 {m:.2f} V 还写得进去，至少要 0.68 V")
    t = sram.read(size)["t100"]
    verdict(0 < t <= 80, f"位线 {t:.0f} ps 降下 100 mV，最多 80 ps")


def main(argv: list[str]) -> int:
    name, folder = argv[0], argv[1] if len(argv) > 1 else "ex"
    if not list(Path(HERE / folder).glob(name + ".*")):
        sys.exit(f"没有找到 {folder}/{name}.*")
    {"aoi21": aoi21, "bulk": bulk, "measure": measure, "vm": vm, "driver": driver, "bitcell": bitcell}[name](folder)
    print(f"PASS  {name}" if ok else f"FAIL  {name}：看上面标着“不对”的几行")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
