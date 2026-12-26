"""图鉴：把每一种毛病都放上测试台量一遍，记下全部读数。后面的程序拿它来查：量到这个数的，可能是哪几种毛病。

    load("count4")   ->  names   量了哪些东西，一项一个名字
                         good    好的板子的读数，次序和 names 一样
                         faults  全部毛病（faults.py 列的）
                         rows    rows[k] 是第 k 种毛病的读数
算过的存在 build/ 里；板子或者程序变了，自己重新算。四个进程，count4 不到一秒，g1 大约半分钟。
"""
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import board
import faults
from bench import Bench

HERE = Path(__file__).resolve().parent
RAILS = {"count4": ["+3V3"], "g1": ["+5V", "+3V3_IN", "+3V3", "+1V2"]}
LEDS = {"count4": ["D4", "D3", "D2", "D1"], "g1": ["D2", "D3"]}


def legs(b):
    """全部接着线的脚。"""
    return [f"{r}.{n}" for r, p in b.parts.items() for n in p.pins if p.kind not in ("H",)]


def measure(b, fault=None, like=None):
    """在一块板子上把该量的都量一遍：{名字: 数}。电阻超量程记成 1e9。"""
    out, t = {}, Bench(b, fault)
    for net in RAILS[b.name]:
        r = t.ohm(net)
        out[f"断电 R {net}"] = 1e9 if r is None else r

    def look(when):
        out[f"{when} I"] = t.amps()
        for led in LEDS[b.name]:
            out[f"{when} 灯 {led}"] = float(t.lit(led))
        for pin in legs(b):
            out[f"{when} V {pin}"] = t.volt(pin) if pin.split(".")[0] in t.parts else 0.0
    t.on(like)
    look("通电")
    if b.name == "count4":
        t.press("SW2").press("SW1").release("SW1").release("SW2")            # 按住清零，按一下计数
        look("清零")
        t.press("SW1")
        look("按住 SW1")
        for _ in range(4):
            t.release("SW1").press("SW1")
        t.release("SW1")
        look("数到 5")
        for _ in range(5):
            t.press("SW1").release("SW1")
        look("数到 10")
        return out
    out["时钟 低"], out["时钟 高"] = t.swing("U1.35")
    t.press("SW6")
    out["按住 SW6 V RST_N"] = t.volt("RST_N")
    u = Bench(b, fault, usb=True, flash=True).on(like)
    out["USB I"], out["USB 认出"], out["flash 编号"] = u.amps(), float(u.seen()), float(u.flash_id())
    out["烧写后 V DONE"], out["烧写后 灯 D3"] = u.volt("DONE"), float(u.lit("D3"))
    return out


def one(job):
    name, k = job
    global _b, _all, _good                                                   # 每个进程里只准备一次
    if "_b" not in globals() or _b.name != name:
        _b = board.load(name)
        _all, _good = faults.everything(_b), Bench(_b).on()
    return list(measure(_b, _all[k], _good).values())


def load(name):
    key = hashlib.sha1()
    for f in [*sorted(HERE.glob("*.py")), board.OUT[name] / f"{name}.net", board.OUT[name] / "board.json"]:
        if f.stem in ("atlas", "bench", "board", "chips", "circuit", "faults", name):
            key.update(f.read_bytes())
    store = HERE / "build" / f"atlas_{name}_{key.hexdigest()[:12]}.json"
    if store.exists():
        return json.loads(store.read_text(encoding="utf-8"))
    b = board.load(name)
    every, good = faults.everything(b), measure(b)
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(one, [(name, k) for k in range(len(every))], chunksize=8))
    out = {"names": list(good), "good": list(good.values()), "faults": every, "rows": rows}
    store.parent.mkdir(exist_ok=True)
    for old in store.parent.glob(f"atlas_{name}_*.json"):
        old.unlink()
    store.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def same(a, b, name):
    """两次读数在表上分不分得开。电压差 30 mV、电流差一成、电阻差两成以内，就当一样。"""
    if " R " in name:
        return abs(a - b) <= 0.2 * max(abs(a), abs(b)) + 0.5
    if name.endswith(" I"):
        return abs(a - b) <= 0.1 * max(abs(a), abs(b)) + 1e-4
    return abs(a - b) <= 0.03


if __name__ == "__main__":
    import sys
    import time
    t0 = time.time()
    a = load(sys.argv[1])
    print(f"{sys.argv[1]}：{len(a['faults'])} 种毛病，每种 {len(a['names'])} 个读数，{time.time() - t0:.1f} 秒")
