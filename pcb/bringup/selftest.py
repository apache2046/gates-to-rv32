"""板子自己检查自己：把自检程序放进 flash，在有毛病的板子上跑，看谁先发现。

    python3 selftest.py                  好的板子和十二种毛病，一种一行
    python3 selftest.py --n 1            只看第 1 种，把控制台上的字全部印出来（0 是好的板子）
芯片是真的那份 RTL（computer/rtl），自检程序是真的那份 C（computer/sw/apps/check）。这里只管一件事：从 KiCad 的网表算出谁和谁连着，
再加上一处毛病，写成接线表交给 selftest/desk.cpp。第一次要用 Verilator 编译，不到一分钟；以后每块板几秒钟。
"""
import csv
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import board
from bench import Bench
from show import answer, given, option, table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "build" / "selftest"
IMAGE = HERE / "data" / "check.img"
# （毛病，一句话）。写法和 faults.py 一样；swap 是两只脚对调，画图时画反了才会这样
CASES = [({}, "好的板子"),
         ({"short": [["U2.2", "U2.3"]]}, "flash 的 IO1、IO2 连了锡"),
         ({"open": ["U2.7"]}, "flash 的 IO3 没有焊上"),
         ({"open": ["U3.7"]}, "PSRAM 的 IO3 没有焊上"),
         ({"open": ["U3.8"]}, "PSRAM 的电源脚没有焊上"),
         ({"short": [["U1.31", "U1.32"]]}, "扩展口的两根线连了锡"),
         ({"gone": ["R47"]}, "蓝灯的电阻没有装"),
         ({"open": ["SW4.2"]}, "右键没有焊上"),
         ({"open": ["R24.2"]}, "绿色高位的电阻没有焊上"),
         ({"swap": [["J2.1", "J2.3"]]}, "红和蓝两根颜色线画反了"),
         ({"open": ["R12.1"]}, "到控制台的线断了"),
         ({"dead": ["Y1"]}, "晶振不起振"),
         ({"gone": ["C19"]}, "flash 的去耦电容没有装")]


def wires(b, fault):
    """接线表：哪些脚在同一个节点上。小电阻（不到 1.1 kΩ，两头都不是电源）当成一段线，上拉电阻记成节点的脾气。"""
    boss = {}

    def root(x):
        while boss.get(x, x) != x:
            x = boss[x]
        return x

    def join(x, y):
        boss[root(x)] = root(y)
    gone, loose, turn, dead = set(fault.get("gone", ())), set(fault.get("open", ())), fault.get("turn", {}), set(fault.get("dead", ()))
    net = {f"{r}.{n}": m for r, p in b.parts.items() for n, m in p.pins.items()}
    for x, y in fault.get("swap", ()):
        net[x], net[y] = net[y], net[x]
    live = {}                                                                # 脚 -> 网络；断开的、落在空焊盘上的，自己一个
    for r, p in b.parts.items():
        for n in {**p.pins, **turn.get(r, {})} if r not in gone else ():
            q, on = f"{r}.{n}", net.get(f"{r}.{turn.get(r, {}).get(n, n)}")
            live[q] = q if q in loose or not on else on
    for x, y in [*fault.get("short", ()), *(k[:2] for k in fault.get("leak", ()) if k[2] < 100)]:
        join(live.get(x, x), live.get(y, y))
    rails = {root(x) for x in ("GND", "+3V3", "+3V3_IN", "+5V", "+1V2")}
    pin = lambda q: root(live[q]) if q in live else q                        # noqa: E731
    pulls, dac, paint = [], [], {"r": "1", "g": "2", "b": "3"}
    for r, p in b.parts.items():
        if p.kind != "R" or r in gone:
            continue
        size, ends = fault.get("value", {}).get(r, p.size), (f"{r}.1", f"{r}.2")
        colour = next((c for c, k in paint.items() if net[f"J2.{k}"] in (net[ends[0]], net[ends[1]])), "")
        if colour:                                                           # 颜色的电阻：390 Ω 是高位，820 Ω 是低位
            near = ends[0] if net[ends[0]] == net[f"J2.{paint[colour]}"] else ends[1]
            far = ends[1] if near == ends[0] else ends[0]
            dac.append((f"vga {colour}{1 if p.size < 500 else 0}", far, near, f"J2.{paint[colour]}"))
        elif pin(ends[0]) in rails or pin(ends[1]) in rails:
            if root("GND") not in (pin(ends[0]), pin(ends[1])):
                pulls.append(pin(ends[1]) if pin(ends[0]) in rails else pin(ends[0]))
        elif size < 1100:
            join(live[ends[0]], live[ends[1]])
    for q in ("Q1", "Q2"):                                                   # 键盘的两根线，经过电平转换的管子
        if q not in gone and pin(f"{q}.1") == root("+3V3"):
            join(live[f"{q}.2"], live[f"{q}.3"])
    with open(ROOT / "computer" / "pins.csv", encoding="utf-8") as h:
        chip = [(r["pin"], r["net"], r["pull"], r["dir"]) for r in csv.DictReader(h)]
    fed = lambda ref, up, down: f"{ref}.{up}" in live and ref not in dead and pin(f"{ref}.{up}") == root("+3V3") and pin(f"{ref}.{down}") == root("GND")     # noqa: E731
    where = {}
    for n, name, pull, way in chip:
        if way != "power" and f"U1.{n}" in live:
            where[f"chip {name}"] = pin(f"U1.{n}")
            pulls += [pin(f"U1.{n}")] if pull == "up" else []
    for ref in ("U2", "U3"):                                                 # 没有电的存储器，一根线也不接
        where.update({f"{ref} {n}": pin(f"{ref}.{n}") for n in "123567" if fed(ref, "8", "4")})
    if fed("J4", "4", "6"):
        where.update({f"J4 {n}": pin(f"J4.{n}") for n in "2357"})
    for key, ref in (("UP", "SW1"), ("DOWN", "SW2"), ("LEFT", "SW3"), ("RIGHT", "SW4"), ("A", "SW5")):
        if f"{ref}.1" in live and pin(f"{ref}.1") == root("GND"):
            where[f"key {key}"] = pin(f"{ref}.2")
    for colour, n, k in (("b", "1", "6"), ("r", "2", "5"), ("g", "3", "4")):
        if fed("D1", k, k) or f"D1.{k}" in live and pin(f"D1.{k}") == root("+3V3"):
            where[f"led {colour}"] = pin(f"D1.{n}")
            pulls.append(pin(f"D1.{n}"))                                     # 没有人拉低，灯自己把它带高
    where.update({"vga hs": pin("J2.13"), "vga vs": pin("J2.14"), "ear sound": pin("J5.T") if joined(b, live, root, gone) else "nowhere"})
    if pin("J3.4") == root("+5V") and pin("J3.3") == root("GND"):
        where.update({"kbd clock": pin("J3.5"), "kbd data": pin("J3.1")})
    if "U4" not in gone | dead:
        where.update({"usb hears": pin("U4.39"), "usb says": pin("U4.38")})
    heard = {pin(f"U1.{n}") for n, name, _, _ in chip if name.startswith("VGA")} | rails
    where.update({name: pin(far) for name, far, near, plug in dac if pin(near) == pin(plug) and pin(far) in heard})      # 电阻的另一头没有人推，这一份颜色就没有了
    loud = {pin(f"U1.{n}") for n, _, _, way in chip if way in ("out", "io")}                                             # 时钟和复位碰到会说话的脚，机器就停
    if "Y1" not in gone | dead and pin("Y1.3") == pin("U1.35") and pin("Y1.4") == root("+3V3") and pin("Y1.2") == root("GND") and not {pin("U1.35"), pin("U1.8")} & loud:
        where["clock runs"] = pin("U1.35")
    where = {name: root(m) for name, m in where.items()}
    number = {m: k for k, m in enumerate(sorted(set(where.values())))}
    out = [f"nodes {len(number)}"] + [f"kind {number[m]} up" for m in sorted({root(m) for m in pulls}) if m in number]
    out += [f"kind {number[root(m)]} {how}" for m, how in (("GND", "low"), ("+3V3", "high")) if root(m) in number]
    return "\n".join(out + [f"{name} {number[m]}" for name, m in where.items()]) + "\n"


def joined(b, live, root, gone):
    """声音从 C43 过去，到耳机插座：电容两头都焊着，另一头和插座的针在一起，这一头和 R39 在一起。"""
    pin = lambda q: root(live[q]) if q in live else q                        # noqa: E731
    if pin("C43.2") == pin("J5.T") and pin("C43.1") == pin("R39.2") and root("GND") not in (pin("C43.1"), pin("C43.2")):
        boss = live["J5.T"]                                                  # 对声音来说，电容是通的：把插座那一头接到芯片这一头
        live.update({q: live["C43.1"] for q, m in live.items() if m == boss})
        return True
    return False


def build():
    """编译 desk.cpp 和芯片。源文件没有变就用上次的。没有 Verilator 返回 None。"""
    sys.path.insert(0, str(ROOT / "tools"))
    from env import tool_env
    import shutil
    env = tool_env()
    if not shutil.which("verilator", path=env["PATH"]):
        return None
    files = [t.strip() for t in (ROOT / "computer/rtl/g1_f.f").read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("//")]
    key = hashlib.sha1()
    for f in [*files, "computer/sim/memory.h", "computer/sim/people.h", "computer/rtl/boot.hex", "computer/rtl/font.hex", "computer/rtl/keys.hex"]:
        key.update((ROOT / f).read_bytes())
    key.update((HERE / "selftest" / "desk.cpp").read_bytes())
    exe, stamp = OUT / "desk", OUT / "stamp"
    if exe.exists() and stamp.exists() and stamp.read_text() == key.hexdigest():
        return exe
    OUT.mkdir(parents=True, exist_ok=True)
    print("正在用 Verilator 编译 …", file=sys.stderr, flush=True)
    cmd = ["verilator", "--cc", "--exe", "--build", "-j", "3", "-O3", "--noassert", "-Wno-fatal", "-Wno-lint", "-Wno-style", "--x-assign", "fast",
           "--x-initial", "unique", "--top-module", "g1_chip", "-GCHIP=0", "-Mdir", str(OUT / "obj"), "-o", str(exe), *files,
           str(HERE / "selftest" / "desk.cpp"), "-CFLAGS", f"-std=c++17 -O3 -I{ROOT / 'computer/sim'} -I{ROOT / 'soc/sim'}", "-MAKEFLAGS", "OPT_FAST=-O3 OPT_SLOW=-O1 OPT_GLOBAL=-O3"]
    p = subprocess.run(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (OUT / "build.log").write_text(p.stdout, encoding="utf-8")
    if p.returncode:
        raise SystemExit("\n".join(p.stdout.splitlines()[-25:]))
    stamp.write_text(key.hexdigest())
    return exe


def play(exe, b, fault, name, done=None):
    """一种毛病：配置那一关用测试台算（bench.py），过了才轮到程序跑。name 是接线表的文件名。"""
    if done is None:
        done = Bench(b, {k: v for k, v in fault.items() if k != "swap"}, usb=True, flash=True).on().done
    f = OUT / f"wires_{name}.txt"
    f.write_text(wires(b, fault), encoding="utf-8")
    p = subprocess.run([str(exe), str(f), str(IMAGE), "computer/rtl/font.hex"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    if p.returncode:
        raise SystemExit(p.stderr)
    head, _, text = p.stdout.partition("text\n")
    got = {"done": done, "text": text, "colors": {}}
    for line in head.splitlines():
        word, _, rest = line.partition(" ")
        if word == "color":
            value, _, name = rest.partition(" ")
            got["colors"][name] = int(value)
        else:
            got[word] = rest
    return got


def paint(v):
    """六位颜色（红红绿绿蓝蓝）叫什么：最亮的那几份定名字，另外的还有一多半，就是淡的。"""
    rgb = v >> 4, v >> 2 & 3, v & 3
    top = max(rgb)
    if min(rgb) == top:
        return ("黑", "暗灰", "灰", "白")[top]
    name = {"100": "红", "010": "绿", "001": "蓝", "110": "黄", "101": "紫", "011": "青"}["".join(str(int(x == top)) for x in rgb)]
    return ("" if top == 3 else "暗") + ("淡" if min(rgb) > top / 2 else "") + name


LAMP = {"dark": "不亮", "r": "红", "g": "绿", "b": "蓝", "rg": "少了蓝", "rb": "少了绿", "gb": "少了红", "quiet": "没有声音", "stuck": "按了没反应", "deaf": "敲了没反应"}


def verdict(got, good):
    """（程序自己说什么，坐在前面的人看见什么）"""
    text, eye = got["text"], []
    for item in got["seen"].split():
        name, _, what = item.partition("=")
        eye.append({"red": "红灯", "green": "绿灯", "blue": "蓝灯", "three": "三只灯", "sound": "声音", "console": "控制台"}.get(name, f"{name} 键") + LAMP.get(what, what))
    tint = [f"{name} 是{paint(got['colors'][name])}的" for name, v in good["colors"].items() if got["colors"].get(name, v) != v]
    eye += tint[:2]                                                          # 说两个就够了，别的词颜色也不对
    if got["ticking"] == "0":
        return "一个字也没有", ["屏幕黑着"]
    if int(got["console"]) < 4:
        eye.append("控制台没有字")
    if got["screen"] != good["screen"]:
        eye.append("屏幕没有画面")
    elif got["complaint"].startswith("显示器") and not good["complaint"]:            # 有一幅画面的行数不对，显示器要重新对一次
        eye.append("画面跳了一下")
    lines = [t for t in text.splitlines() if t.strip()]
    bad = [t.split(":")[0] for t in lines if t.endswith(": BAD")]
    last = next((t for t in lines if " of 9 ok" in t), "")
    if last:
        said = last.split(".")[0] + ("" if not bad else "，BAD：" + "、".join(bad))
    else:
        said = lines[-1] if len(lines) == 1 else lines[1] if lines else "一个字也没有"
    return said, eye


def main():
    exe = build()
    if exe is None:
        print("SKIP  没有找到 Verilator，不做这个实验（python3 tools/setup.py 会装）")
        return
    b = board.load("g1")
    if given("n"):
        got = play(exe, b, CASES[int(option("n", 0))][0], given("n"))
        print(f"  {CASES[int(option('n', 0))][1]}；DONE 灯{'亮' if got['done'] else '不亮'}")
        print("\n".join("  | " + t for t in got["text"].rstrip().splitlines()))
        return
    with ThreadPoolExecutor(4) as pool:
        all_ = list(pool.map(lambda n: play(exe, b, CASES[n][0], n), range(len(CASES))))
    rows = []
    for (_, what), got in zip(CASES, all_):
        said, eye = verdict(got, all_[0])
        rows.append((what, "亮" if got["done"] else "不亮", said if got["done"] else "（没有轮到它）", "，".join(eye) or "–", got["ms"]))
    if answer([[*r, g["fights"], g["complaint"]] for r, g in zip(rows, all_)]):
        return
    table(("毛病", "DONE 灯", "程序说", "人看见"), [r[:4] for r in rows], left=(0, 1, 2, 3))


if __name__ == "__main__":
    main()
