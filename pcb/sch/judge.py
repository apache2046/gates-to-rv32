"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-名字 用的就是它。

每一项先打印算出来、仿真出来的结果，再说合不合格；全部合格，最后一行是 PASS。
"""
import importlib.util
import sys
from concurrent.futures import ThreadPoolExecutor

import boot
import budget
import dac
import rules
from net import Board, load
from show import HERE

# 选稳压器的三件事：输入最低、最高几伏，要多少毫安，周围多热。锂电池从充满的 4.2 V 用起，用到几伏是要读者自己算的
JOBS = {"A": ("USB 供电，全部负载同时最大", 4.40, 5.50, 331, 40), "B": ("一节锂电池，充满的时候", 4.20, 4.20, 150, 40), "C": ("12 V 的电源适配器", 11.4, 12.6, 200, 25)}
LOGS = {"a": {}, "b": {}, "c": {"flip": True}, "d": {}, "e": {}}                # 每份日志是怎样仿真出来的
ok = True


def verdict(good, text):
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def module(name, folder):
    """把练习的 .py 当模块读进来。"""
    spec = importlib.util.spec_from_file_location(name, HERE / folder / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def repair(folder):
    b, right = load(HERE / folder / "repair.txt"), load(HERE / "sol" / "repair.txt")
    same = set(b.parts) == set(right.parts)
    verdict(same, f"{len(b.parts)} 个器件" + ("" if same else f"，原来是 {len(right.parts)} 个，不能增减，位号也不能改"))
    if "U1" not in b.parts:
        return
    left = [t[1] for t in rules.run(b) if t[3]]
    verdict(not left, f"检查单上还有 {len(left)} 条不满足" + ("，make rules NET=ex/repair.txt 看是哪几条" if left else ""))
    with ThreadPoolExecutor(2) as pool:
        runs = list(pool.map(lambda flip: boot.simulate(b, flip=flip, quick=True, folder=f"ex_repair{int(flip)}"), (False, True)))
    for (rc, text), how in zip(runs, ("", "（插头翻过来插）")):
        verdict(rc == 0, f"通电{how}：{text.splitlines()[-1]}")


def choose(folder):
    mine = module("choose", folder)
    pick = mine.CHOICE
    for job, (what, lo, hi, ma, ta) in JOBS.items():
        name = pick.get(job, "")
        head = f"{job}  {what}，{f'{lo:.2f} – ' if lo < hi else ''}{hi:.2f} V 变成 3.3 V，{ma} mA，周围 {ta} °C："
        able = [r for r in budget.REGS.values() if r["volt"] == 3.3 and hi <= r["vmax"] and min(budget.carry(r, lo, ta), budget.carry(r, hi, ta)) >= ma]
        if name is None:
            verdict(not able, head + ("表里确实没有一只能用" if not able else "表里有能用的"))
            continue
        r = budget.REGS.get(name)
        if r is None or r["volt"] != 3.3:
            verdict(False, head + (f"没有 {name} 这一只 3.3 V 的稳压器" if name else "还没有选"))
            continue
        watt, tj = budget.heat(r, hi, ma, ta)
        want, first = budget.drop(r, ma), r["drop"][0][0]
        why = []
        if hi > r["vmax"]:
            why.append(f"它的输入最高 {r['vmax']:g} V")
        if lo - 3.3 < want:
            why.append(f"输入最低的时候只高出 {lo - 3.3:.2f} V，手册在高出 {want:.2f} V 的时候才保证" + (f"（那是 {first:g} mA 的数，更小的电流没有写）" if ma < first else ""))
        if ma > 1000 * r["imax"]:
            why.append(f"额定只有 {1000 * r['imax']:.0f} mA")
        if tj > r["tj"]:
            why.append("太热")
        verdict(not why, head + f"{name} 发热 {watt:.2f} W，结温 {tj:.0f} °C" + ("；" + "；".join(why) if why else ""))
    r = budget.REGS.get(pick.get("B") or "")
    if r:                                                           # 电池一路往下掉，3.3 V 保证到哪里为止
        want, stop = budget.drop(r, JOBS["B"][3]), getattr(mine, "STOP", 0)
        good = abs(stop - 3.3 - want) <= 0.02
        verdict(good, f"B  你说电池降到 {stop:g} V，{r['name']} 就不能保证 3.3 V 了" + (f"：送 150 mA 时要高出 {want:.2f} V，对得上" if good else "：和它的手册对不上，150 mA 的时候，输入要高出几伏？"))


def dac3(folder):
    ohms = tuple(module("dac3", folder).OHMS)
    series = {x * m for m in (10, 100) for x in dac.E24}
    good = len(ohms) == 3 and all(x in series for x in ohms)
    verdict(good, f"三个电阻：{' '.join(map(str, ohms))} Ω" + ("" if good else "；要三个，都在 E24 系列里，100 – 9100 Ω"))
    if good:
        v, off = dac.levels(ohms), dac.error(ohms)
        verdict(off <= 0.015, "八档 " + " ".join(f"{x:.3f}" for x in v) + f" V，离等分最远 {1000 * off:.1f} mV（要 15 以内）")


def missing(folder):
    answer = module("missing", folder).MISSING

    def one(key):
        ref = answer.get(key, "")
        if not ref or ref not in load().parts:
            return False, f"{key}：" + (f"板上没有 {ref}" if ref else "还没有写")
        _, text = boot.simulate(load().changed(without=[ref]), quick=True, folder=f"ex_missing_{key}", **LOGS[key])
        same = text.strip() == (HERE / "ex" / "log" / f"{key}.txt").read_text(encoding="utf-8").strip()
        return same, f"{key}：去掉 {ref} 重新仿真，日志" + ("一个字也不差" if same else "不一样")
    with ThreadPoolExecutor(3) as pool:
        for good, text in pool.map(one, LOGS):
            verdict(good, text)


def rule(folder):
    check = module("rule", folder).check
    good = load()

    def joined():                                                   # 两片的片选接在了同一根线上
        parts = good.changed().parts
        parts["U3"].pins["1"] = good.net("U2.1")
        return Board(list(parts.values()))
    cases = [("G1 的板子", good, False), ("U3 的 2、5 号脚接反", good.changed(swap=["U3.2", "U3.5"]), True),
             ("U3 的 3、7 号脚接反", good.changed(swap=["U3.3", "U3.7"]), True), ("U3 的时钟没有接", good.changed(cut=["U3.6"]), True),
             ("两片的 7 号脚都空着", good.changed(cut=["U2.7", "U3.7"]), True), ("两片共用一根片选", joined(), True),
             ("没有焊 PSRAM", good.changed(without=["U3"]), False)]
    for name, b, wrong in cases:
        got = list(check(b) or ())
        verdict(bool(got) == wrong, f"{name}：你说“{'；'.join(map(str, got)) if got else '没有问题'}”")


if __name__ == "__main__":
    name, folder = sys.argv[1:3]
    {"repair": repair, "choose": choose, "dac3": dac3, "missing": missing, "rule": rule}[name](folder)
    print(f"PASS  练习 {name}" if ok else f"FAIL  练习 {name}：看上面写着“不对”的行")
    sys.exit(0 if ok else 1)
