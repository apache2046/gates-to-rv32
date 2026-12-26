"""仿真 IO 单元里面的晶体管：输出有多大劲、输入在哪里翻转、上电时脚上是什么、静电打进来怎么走。只用标准库。

    python3 pad.py models       先把 IHP 的晶体管模型编译成 ngspice 认得的样子（几秒钟，只做一次）
    python3 pad.py out          三种输出单元：短路电流，带 15 pF 时的延迟和边沿；三个工艺角
    python3 pad.py in           输入单元：在多少伏翻转，有没有回差，边沿慢又带纹波时内核看到几个边沿
    python3 pad.py power        3.3 V 和 1.2 V 先后上电，焊盘上是什么
    python3 pad.py clamp        电源升得多快，钳位电路会把它当成静电
    python3 pad.py esd          人体模型 2 kV 打在一个输入脚上（两三分钟）
    python3 pad.py check        算出来的短路电流和 IHP 自己文档里的表对一遍

电路就是 PDK 里 IO 单元的 SPICE 网表，一个晶体管都没有简化。晶体管用的是 PSP 模型，写成 Verilog-A，要先编译成 .osdi：
编译器 openvaf-r 由 python3 tools/setup_gds.py --ihp --spice 装好；ngspice 和“跨时钟域”那一章用的是同一个。
每次仿真的网表、日志和波形都留在 build/pad/ 里。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chip  # noqa: E402
from env import tool_env, which  # noqa: E402

IHP = chip.PDK_ROOT / chip.PDK
IO = IHP / "libs.ref" / "sg13g2_io"
MODELS = IHP / "libs.tech" / "ngspice" / "models"
WORK = chip.BUILD / "pad"
OSDI = WORK / "osdi"
COMPILING = threading.Lock()
VAF = chip.gds.HOME / "openvaf" / "vacask" / "bin" / "openvaf-r"
# 工艺角：晶体管、电阻、二极管各用哪一份参数，1.2 V 和 3.3 V 的电源偏到多少，温度
CORNERS = {"典型": ("tt", "typ", "tt", 1.20, 3.30, 25), "最慢": ("ss", "wcs", "ss", 1.08, 2.97, 125), "最快": ("ff", "bcs", "ff", 1.32, 3.63, -40)}
STRENGTH = (4, 16, 30)


def missing() -> str:
    """缺什么，就说缺什么、怎么装；什么都不缺，返回空的。"""
    setup = "在课程根目录运行 python3 tools/setup_gds.py --ihp --spice"
    if not (IO / "spice" / "sg13g2_io.spice").exists():
        return f"没有装 IHP 的工艺库，{setup}"
    if not OSDI.exists() and not VAF.exists():
        return f"没有装晶体管模型的编译器，{setup}"
    return "" if which("ngspice") else "没有 ngspice，macOS 上 brew install ngspice，Ubuntu 上 sudo apt install ngspice"


def models() -> int:
    """Verilog-A → .osdi，选项和 PDK 里 openvaf-compile-va.sh 的一样。

    先编译到旁边的 osdi.part 里，四个都好了才改成正式的名字：半路停掉，也不会留下一个看着像做完了的目录。"""
    if not VAF.exists():
        sys.exit("还没有编译器。先在课程根目录运行：python3 tools/setup_gds.py --ihp --spice")
    part = OSDI.with_name("osdi.part")
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    va = IHP / "libs.tech" / "verilog-a"
    for src in ("psp103/psp103.va", "psp103/psp103_nqs.va", "r3_cmc/r3_cmc.va", "mosvar/mosvar.va"):
        out, t0 = part / (Path(src).stem + ".osdi"), time.time()
        subprocess.run([str(VAF), "-D__NGSPICE__", "-o", str(out), src], cwd=va, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"  {src:<22}{out.stat().st_size / 1000:7.0f} KB  {time.time() - t0:.1f} s")
    shutil.rmtree(OSDI, ignore_errors=True)
    part.rename(OSDI)
    return 0


def head(corner: str, io: Path = IO / "spice" / "sg13g2_io.spice", values: bool = True) -> str:
    m, r, d, vdd, vio, temp = CORNERS[corner]
    libs = (("MOShv", f"mos_{m}"), ("MOSlv", f"mos_{m}"), ("RES", f"res_{r}"), ("DIO", f"dio_{d}"))
    return (".global sub!\n" + "".join(f".lib '{MODELS}/corner{a}.lib' {b}\n" for a, b in libs) + f".include '{io}'\n.temp {temp}\n"
            + (f".param vdd={vdd} vio={vio}\nVdd vdd 0 {{vdd}}\nVio iovdd 0 {{vio}}\n" if values else ""))


def spice(name: str, text: str) -> str:
    """跑一次 ngspice，返回它的输出。"""
    with COMPILING:                                             # 四个仿真同时开始：模型由先到的那个编译，别的等它
        if not OSDI.exists():
            models()
    w = WORK / name
    w.mkdir(parents=True, exist_ok=True)
    (w / ".spiceinit").write_text("".join(f"osdi '{p}'\n" for p in sorted(OSDI.glob("*.osdi"))), encoding="utf-8")
    (w / "in.cir").write_text(f"* {name}\n{text}.end\n", encoding="utf-8")
    env = tool_env() | {"SPICE_USERINIT_DIR": str(w)}
    r = subprocess.run(["ngspice", "-b", "in.cir"], cwd=w, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace")
    (w / "log.txt").write_text(out, encoding="utf-8")
    return out


def values(out: str) -> dict[str, float]:
    return {m[1].lower(): float(m[2]) for m in re.finditer(r"^\s*([\w#]+)\s*=\s*([-+0-9.eE]+)", out, re.M)}


def wave(name: str, tran: str, circuit: str, vectors: str) -> list[list[float]]:
    """瞬态仿真，返回每个时刻一行：时间，然后是各个信号。"""
    (WORK / name / "out.txt").unlink(missing_ok=True)
    out = spice(name, circuit + f".tran {tran}\n.control\nrun\nset wr_singlescale\nlet i3v3 = -i(Vio)\nwrdata out.txt {vectors}\n.endc\n")
    f = WORK / name / "out.txt"
    if not f.exists():
        sys.exit(f"{name} 没有算完：{out.strip().splitlines()[-1][:150]}")
    return [[float(x) for x in t.split()] for t in f.read_text(encoding="utf-8").splitlines() if t.strip()]


def many(jobs: list) -> list:
    with ThreadPoolExecutor(4) as ex:
        return [f.result() for f in [ex.submit(*j) for j in jobs]]


# ───────────────────────────────── 输出 ─────────────────────────────────
def short(corner: str, ma: int) -> tuple[float, float]:
    """输出 0 时把焊盘硬拉到 3.3 V，输出 1 时硬拉到 0 V：各流过多少毫安。"""
    v = values(spice(f"short_{corner}_{ma}", head(corner) + f"""Vc c2p 0 0
Vp pad 0 {{vio}}
X1 pad c2p vdd 0 iovdd 0 sg13g2_IOPadOut{ma}mA
.control
op
let sink = -i(Vp)
print sink
alter Vc = {CORNERS[corner][3]}
alter Vp = 0
op
let source = i(Vp)
print source
.endc
"""))
    return v["sink"] * 1000, v["source"] * 1000


def edge(corner: str, ma: int, pf: float) -> dict[str, float]:
    return values(spice(f"out_{corner}_{ma}_{pf:g}", head(corner) + f"""Vc c2p 0 pulse(0 {{vdd}} 5n 0.1n 0.1n 49.9n 100n)
X1 pad c2p vdd 0 iovdd 0 sg13g2_IOPadOut{ma}mA
C1 pad 0 {pf}p
.tran 0.02n 105n
.meas tran up   trig v(c2p) val='vdd/2' rise=1 targ v(pad) val='vio/2' rise=1
.meas tran down trig v(c2p) val='vdd/2' fall=1 targ v(pad) val='vio/2' fall=1
.meas tran rise trig v(pad) val='0.1*vio' rise=1 targ v(pad) val='0.9*vio' rise=1
.meas tran fall trig v(pad) val='0.9*vio' fall=1 targ v(pad) val='0.1*vio' fall=1
"""))


def output(pf: float = 15) -> int:
    keys = [(c, ma) for c in CORNERS for ma in STRENGTH]
    a, b = many([(short, *k) for k in keys]), many([(edge, *k, pf) for k in keys])
    print(f"工艺角  单元      短路电流：拉低 / 拉高    带 {pf:g} pF：延迟 升 / 降      边沿（10 % – 90 %）升 / 降")
    for (c, ma), (lo, hi), e in zip(keys, a, b):
        n = {k: v * 1e9 for k, v in e.items()}
        print(f"{c}    {ma:>2} mA   {lo:8.1f} / {hi:4.1f} mA        {n['up']:6.2f} / {n['down']:5.2f} ns      {n['rise']:8.2f} / {n['fall']:5.2f} ns")
    return 0


def check() -> int:
    """IHP 用自己的脚本仿真过短路电流，结果在 IO 单元的文档里。两边用的是同一份网表、同一套模型，仿真的人不同。"""
    t = (IO / "doc" / "DriveStrengthSim.html").read_text(encoding="utf-8", errors="replace")
    rows = re.findall(r"<td><em>sg13g2_IOPadOut(\d+)mA</em></td>\s*((?:<td>[\d.]+ mA</td>\s*){7})", t)              # 先是拉低的三行，再是拉高的三行
    doc = [[float(x) for x in re.findall(r"([\d.]+) mA", r)] for _, r in rows]
    if [r[0] for r in rows] != ["4", "16", "30"] * 2:
        sys.exit("文档里的表和预想的不一样")
    bad = 0
    for col, c in ((0, "典型"), (1, "最快"), (4, "最慢")):
        for k, ma in enumerate(STRENGTH):
            got, want = short(c, ma), (doc[k][col], doc[3 + k][col])
            ok = all(abs(g - w) <= 0.06 + 0.01 * w for g, w in zip(got, want))
            bad += not ok
            print(f"  {'对' if ok else '错'}  {c} {ma:>2} mA   算出 {got[0]:6.2f} / {got[1]:6.2f}   文档 {want[0]:5.1f} / {want[1]:5.1f}")
    print("FAIL  和文档不一样" if bad else "PASS  9 组短路电流都和 IHP 的文档一致")
    return 1 if bad else 0


# ───────────────────────────────── 输入 ─────────────────────────────────
def threshold(corner: str) -> dict[str, float]:
    """焊盘从 0 慢慢升到 3.3 V 再降回来，看内核那一边在哪里翻。"""
    v = values(spice(f"in_{corner}", head(corner) + """X1 pad p2c vdd 0 iovdd 0 sg13g2_IOPadIn
C1 p2c 0 20f
Vp pad 0 pwl(0 0 100u {vio} 200u 0 210u 0 210.001u {vio} 210.021u {vio} 210.022u 0 210.05u 0)
.tran 0.02u 210.05u
.meas tran t1 when v(p2c)='vdd/2' cross=1
.meas tran t2 when v(p2c)='vdd/2' cross=2
.meas tran up trig v(pad) val='vio/2' rise=2 targ v(p2c) val='vdd/2' rise=2
.meas tran down trig v(pad) val='vio/2' fall=2 targ v(p2c) val='vdd/2' fall=2
"""))
    vio = CORNERS[corner][4]
    return v | {"rising": v["t1"] / 100e-6 * vio, "falling": (200e-6 - v["t2"]) / 100e-6 * vio, "vio": vio}


def ripple() -> tuple[list, list]:
    """按键松开：电阻给 1 µs 的 RC 充电，线上混进 200 mV、5 MHz 的纹波。"""
    w = wave("in_ripple", "1n 3u", head("典型") + """X1 pad p2c vdd 0 iovdd 0 sg13g2_IOPadIn
C1 p2c 0 20f
B1 pad 0 V = 3.3*(1-exp(-time/1u)) + 0.1*sin(2*3.14159265*5e6*time)
""", "v(pad) v(p2c)")
    return w, [b[0] for a, b in zip(w, w[1:]) if (a[2] > 0.6) != (b[2] > 0.6)]


def input_() -> int:
    for c, v in zip(CORNERS, many([(threshold, c) for c in CORNERS])):
        print(f"{c}   升到 {v['rising']:.2f} V 翻成 1，降到 {v['falling']:.2f} V 翻成 0（电源 {v['vio']} V 的一半左右）；延迟 {v['up'] * 1e9:.2f} / {v['down'] * 1e9:.2f} ns")
    _, e = ripple()
    print(f"慢边沿带 200 mV 纹波：焊盘上只升了一次，内核看到 {len(e)} 个边沿：" + "、".join(f"{t * 1e6:.3f}" for t in e) + " µs")
    return 0


# ───────────────────────────────── 上电 ─────────────────────────────────
PADS = {"Out16，内核要送 0": ("X1 pad c vdd 0 iovdd 0 sg13g2_IOPadOut16mA\nRc c 0 1\n", "100k 到地"),
        "TriOut16，不许输出": ("X1 pad c e vdd 0 iovdd 0 sg13g2_IOPadTriOut16mA\nRc c 0 1\nRe e 0 1\n", "100k 到地")}
ORDER = {"3.3 V 先来": ("pwl(0 0 100u 3.3)", "pwl(0 0 400u 0 500u 1.2)"), "1.2 V 先来": ("pwl(0 0 400u 0 500u 3.3)", "pwl(0 0 100u 1.2)")}


def powerup(order: str, pad: str, corner: str = "典型") -> list[list[float]]:
    vio, vdd = ORDER[order]
    return wave(f"power_{order[0]}_{pad.split('，')[0]}_{corner}", "0.2u 600u",
                head(corner, values=False) + f"Vio iovdd 0 {vio}\nVdd vdd 0 {vdd}\n" + PADS[pad][0] + "Rl pad 0 100k\nC1 pad 0 15p\n.options method=gear reltol=1e-4\n",
                "v(pad) i3v3 v(iovdd) v(vdd)")


def power() -> int:
    keys = [(o, p, c) for o in ORDER for p in PADS for c in CORNERS]
    print("先来的电源用 100 µs 升上去，300 µs 以后另一个才开始升。焊盘上有 100 kΩ 接地")
    print(f"{'':<34}150 µs    350 µs    600 µs（两个都到齐了）")
    for (o, p, c), w in zip(keys, many([(powerup, *k) for k in keys])):
        at = [min(w, key=lambda q: abs(q[0] - t))[1] for t in (150e-6, 350e-6, 600e-6)]
        print(f"{o}  {p:<16}{c}  " + "  ".join(f"{abs(v):5.2f} V " for v in at))
    return 0


# ───────────────────────────────── 静电 ─────────────────────────────────
RAIL = "".join(f"Xc{k} vdd vss iovdd 0 sg13g2_IOPadIOVdd\n" for k in range(3))      # 环上有三个 3.3 V 焊盘，每个里面都有一个钳位


def clamp() -> int:
    ts = ("0.01", "0.1", "1", "10", "100")
    jobs = [(wave, f"clamp_{t}", f"{max(5 * float(t), 5) / 2000}u {max(5 * float(t), 5)}u",
             head("典型", values=False) + f"Vio iovdd 0 pwl(0 0 {t}u 3.3)\nVd vdd 0 0\nVs vss 0 0\n" + RAIL, "i3v3") for t in ts]
    for t, w in zip(ts, many(jobs)):
        top = max(q[1] for q in w)
        print(f"3.3 V 用 {t:>4} µs 升上来：三个钳位最多流过 " + (f"{top * 1e3:6.0f} mA" if top > 1e-3 else f"{top * 1e6:6.1f} µA") + f"，升完以后 {w[-1][1] * 1e6:.2f} µA")
    return 0


def esd_netlist() -> Path:
    """IO 单元里那两个大二极管，网表用的是“天线二极管”的模型，只管反向，正向串着一千欧。
    IHP 另有一套静电用的二极管模型，其中 diodevdd_4kv、diodevss_4kv 和它们一样大（70 µm²），这里换成那两个。"""
    t = (IO / "spice" / "sg13g2_io.spice").read_text(encoding="utf-8")
    for name, new in (("DCNDiode", "X1 guard cathode anode diodevss_4kv\nXR0 anode sub! ptap1 R=5.191\n"),
                      ("DCPDiode", "X1 cathode anode guard diodevdd_4kv\nXR0 guard sub! ptap1 R=17.289\n")):
        t, n = re.subn(rf"(\.subckt sg13g2_{name} anode cathode guard\n)(?:X.*\n)+", lambda m: m[1] + new, t)
        assert n == 1, name
    out = WORK / "sg13g2_io_esd.spice"
    out.write_text(t, encoding="utf-8")
    return out


def hbm(volt: int, clamps: bool) -> list[list[float]]:
    """人体模型：100 pF 充到 2 kV，经过 1.5 kΩ 放出来，电流几纳秒升到 1.25 A，再用 150 ns 慢慢落下去。芯片没有上电，只有 IOVSS 接地。"""
    return wave(f"esd_{'plus' if volt > 0 else 'minus'}_{'with' if clamps else 'without'}", "0.05n 400n",
                head("典型", esd_netlist(), values=False) + f".include '{MODELS}/sg13g2_esd.lib'\nVio nc 0 0\nRn nc 0 1k\n"
                + f"B1 0 pad I = {volt / 1500:.4f}*(1-exp(-time/2n))*exp(-time/150n)\nX1 pad p2c vdd vss iovdd 0 sg13g2_IOPadIn\n" + (RAIL if clamps else "")
                + "Rs vss 0 0.1\nCd vdd vss 100p\nCi iovdd 0 100p\n.options method=gear\n", "v(pad) v(iovdd) x1.xi0.net1")


def esd() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    esd_netlist()
    keys = [(v, c) for v in (2000, -2000) for c in (True, False)]
    for (v, c), w in zip(keys, many([(hbm, *k) for k in keys])):
        f = max if v > 0 else min
        print(f"{v:+d} V，{'有三个钳位' if c else '没有钳位  '}：焊盘 {f(q[1] for q in w):6.1f} V，3.3 V 电源线 {max((q[2] for q in w), key=abs):5.1f} V，"
              f"输入管的栅极 {f(q[3] for q in w):6.1f} V")
    return 0


if __name__ == "__main__":
    os.environ.setdefault("LC_ALL", "C.UTF-8")
    todo = {"models": models, "out": output, "in": input_, "power": power, "clamp": clamp, "esd": esd, "check": check}
    if len(sys.argv) != 2 or sys.argv[1] not in todo:
        sys.exit(__doc__)
    if sys.argv[1] != "models" and (why := missing()):
        if sys.argv[1] != "check":
            sys.exit(f"仿真不了：{why}")
        print(f"跳过：{why}。IO 单元的电流没有和 IHP 的文档核对")
        sys.exit(0)
    sys.exit(todo[sys.argv[1]]())
