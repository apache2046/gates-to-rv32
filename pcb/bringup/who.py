"""第一次通电的步骤表没有抓住的毛病，后来是谁发现的：自检程序，坐在前面的人，还是谁也没有。

    python3 who.py               每一种毛病算一遍，数一数
    python3 who.py --run 1       不算，真的一种一种跑自检程序，看算得对不对（接线不同的有两百种，四个进程，第一次十分钟上下）
怎么算：有毛病的板子和好板子的接线表（selftest.py）比。器件的一只脚找不到芯片了，或者旁边多出来一个会说话的，它管的事就会出错。
接线表里看不出变化的，自检程序和人都不会发现。
"""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import board
import first
import selftest
from show import answer, option, table

# （谁，看见什么，接线表里哪些名字归它管）。次序就是发现的次序，一种毛病只算给第一个
WHO = [("一个字也没有", "", ("clock",)), ("自检程序", "说 flash 里没有程序", ("U2",)), ("自检程序", "说 PSRAM 不对", ("U3",)),
       ("自检程序", "说扩展口不对", ("chip EXT",)), ("自检程序", "说存储卡不对", ("J4",)), ("自检程序和眼睛", "灯不亮，按键没反应", ("key", "led")),
       ("眼睛", "屏幕的颜色不对，或者没有画面", ("vga",)), ("眼睛", "控制台没有字，或者不听话", ("usb",)), ("耳朵", "没有声音", ("ear",)),
       ("手指", "键盘敲了没反应", ("kbd",))]


def signs(text):
    """接线表 -> {名字: (和谁在一起, 接着地还是电源)}"""
    node, kind = {}, {}
    for line in text.splitlines()[1:]:
        *name, n = line.split()
        if name[0] == "kind":
            kind[name[1]] = n
        else:
            node[" ".join(name)] = n
    mates = {}
    for name, n in node.items():
        mates.setdefault(n, set()).add(name)
    return {name: (frozenset(mates[n]), kind.get(n) if kind.get(n) != "up" else None) for name, n in node.items()}


# 会说话的脚。一直在说的：芯片的输出；有事才说的：双向的数据线、开漏的灯、存储器的数据脚。别的都只听，或者只在你按下去的时候才说
LOUD = ("chip SD_CS", "chip SD_SCK", "chip SD_MOSI", "chip VGA", "chip AUDIO", "chip UART_TX", "chip QSPI_SCK", "chip FLASH_CS", "chip PSRAM_CS")
SOFT = ("chip QSPI_IO", "chip EXT", "chip LED", "U2 2", "U2 3", "U2 5", "U2 7", "U3 2", "U3 3", "U3 5", "U3 7", "J4 7", "usb says")


def notice(good, bad):
    """第几个人先发现；谁也没有发现是 None。"""
    def broken(name):
        if name not in bad:
            return True
        (mates, kind), (now, was) = good[name], bad[name]
        chip = {m for m in mates if m.startswith("chip")}
        noise = LOUD + ("key",) if name.startswith(("key", "kbd")) else LOUD + SOFT    # 按键的线上偶尔有人说一句，不要紧；两只键连在一起就不行
        return kind != was or not chip <= now or any(m.startswith(noise) for m in now - mates)
    moved = {name for name in good if broken(name)}
    return next((k for k, (_, _, heads) in enumerate(WHO) if any(m.startswith(heads) for m in moved)), None)


def main():
    a, b = first.load("g1"), board.load("g1")
    left = [k for k, c in enumerate(first.walk(a, "g1")) if c is None]
    good = signs(selftest.wires(b, {}))
    by = {k: notice(good, signs(selftest.wires(b, a["faults"][k]))) for k in left}
    if option("run", 0):
        return run(a, b, left, by)
    rows = [(who, what, sum(v == n for v in by.values())) for n, (who, what, _) in enumerate(WHO)]
    none = [k for k in left if by[k] is None]
    kinds = {}
    for k in none:
        f, p = a["faults"][k], b.parts[a["faults"][k]["part"]]
        what = "电容，多半是去耦的" if p.kind == "C" else "插座、插针，还没有插东西" if p.kind == "J" else "上拉电阻，或者阻值差一档" if p.kind == "R" else "芯片的脚和别的"
        kinds.setdefault(what, []).append(f["eye"])
    kinds = sorted(((w, len(e), sum(e)) for w, e in kinds.items()), key=lambda r: -r[1])
    if answer({"all": len(a["faults"]), "table": len(a["faults"]) - len(left), "rows": rows, "none": len(none), "kinds": kinds,
               "eye": sum(a["faults"][k]["eye"] for k in none)}):
        return
    table(("谁发现的", "看见什么", "多少种"), [("第一次通电的步骤表", "", len(a["faults"]) - len(left)), *(r for r in rows if r[2]), ("谁也没有发现", "", len(none))], left=(0, 1))
    print()
    table(("谁也没有发现的，是谁", "多少种", "其中放大镜看得见"), kinds)


def run(a, b, left, by):
    """接线表一样的只跑一次；跑过的记在 build/selftest/ran 里，程序或者接线变了才重跑。"""
    exe, ran = selftest.build(), selftest.OUT / "ran"
    ran.mkdir(exist_ok=True)
    stamp = (selftest.OUT / "stamp").read_text()
    where = {k: hashlib.sha1((stamp + selftest.wires(b, a["faults"][k] if k >= 0 else {})).encode()).hexdigest()[:20] for k in (-1, *left)}

    def one(key):
        f = ran / f"{key}.json"
        if not f.exists():
            k = next(k for k, v in where.items() if v == key)
            f.write_text(json.dumps(selftest.play(exe, b, a["faults"][k] if k >= 0 else {}, key, done=True)), encoding="utf-8")
            (selftest.OUT / f"wires_{key}.txt").unlink()
        return json.loads(f.read_text(encoding="utf-8"))
    keys = sorted(set(where.values()))
    with ThreadPoolExecutor(4) as pool:
        got = dict(zip(keys, pool.map(one, keys)))
    good = got[where[-1]]
    says = {key: selftest.verdict(g, good) for key, g in got.items()}
    seen = {k: says[where[k]] != says[where[-1]] for k in left}
    odd = [k for k in left if seen[k] != (by[k] is not None and WHO[by[k]][2] != ("kbd",))]
    print(f"  {len(left)} 种毛病，接线不同的有 {len(keys) - 1} 种，每种都跑了一遍自检程序：{len(left) - len(odd)} 种毛病和算的一样，{len(odd)} 种不一样")
    for k in odd:
        said, eye = says[where[k]]
        print(f"  {a['faults'][k]['say']}：算的是{WHO[by[k]][1] or WHO[by[k]][0] if by[k] is not None else '没有人发现'}，跑出来是{'，'.join([said, *eye]) if seen[k] else '没有人发现'}")


if __name__ == "__main__":
    main()
