"""功耗报告信不信得过：拿一只触发器，翻开库文件自己算一个下限，再看 OpenSTA 怎么说。只用标准库。

    python3 flop_power.py            三种写法各报多少微瓦，哪一种比下限还低
    python3 flop_power.py why        工具以为每根线多久变一次
    python3 flop_power.py lib        库文件里时钟脚的那张表
    python3 flop_power.py check      正确的两种写法都不低于下限，写错的那一种要被下限抓住
    python3 flop_power.py chip hello 同一件事放到做好的芯片上（要先跑完 make hello）

库是 IHP 的标准单元（python3 tools/setup.py --ihp），OpenSTA 是静态时序那一章装好的（python3 tools/setup.py --sta）。
电路只有两个单元：时钟从引脚进来，先过一个输入单元，再到触发器。时序工具眼里，输入单元就是一个缓冲器。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import pdks  # noqa: E402
from env import tool_env, which  # noqa: E402

LIB = pdks.corner_file(pdks.get("ihp"), "tt")
FF, SLEW, MHZ = "sg13g2_dfrbpq_1", 0.0966, 25.0          # 边沿取表里现成的一列，不用插值
WORK = HERE / "build" / "flop_power"

NETLIST = f"""module chip (input clk_pin, input d, output q);
  wire clk;
  sg13g2_buf_8 pad (.A(clk_pin), .X(clk));
  {FF} ff (.CLK(clk), .D(d), .RESET_B(1'b1), .Q(q));
endmodule
"""
# 三种写法：（说明，create_clock 写在哪里，再加一句什么）
WAYS = {
    "port": ("时钟定义在引脚上", "[get_ports clk_pin]", ""),
    "pin": ("时钟定义在输入单元的出口上", "[get_pins pad/X]", ""),
    "say": ("同上，再写明每根线多久变一次", "[get_pins pad/X]", "set_power_activity -global -activity 0.2 -duty 0.5"),
}


def ready() -> str:
    if not LIB.exists():
        sys.exit("还没有 IHP 的标准单元库。先在课程根目录运行：python3 tools/setup.py --ihp")
    if not which("sta"):
        sys.exit("还没有 OpenSTA。先在课程根目录运行：python3 tools/setup.py --sta")
    return LIB.read_text(encoding="utf-8")


def group(text: str, head: str, at: int = 0) -> str:
    """从 head 开始的那一组花括号，连同里面的内容。"""
    i = text.index(head, at)
    depth, k = 0, text.index("{", i)
    while True:
        depth += (text[k] == "{") - (text[k] == "}")
        k += 1
        if depth == 0:
            return text[i:k]


def clock_pin(text: str) -> list[tuple[str, float, float]]:
    """时钟脚每升一次、每降一次，单元内部花掉多少飞焦：（什么状态下，升，降）。库里的单位是皮焦。"""
    pin = group(group(text, f"cell ({FF})"), "pin (CLK)")
    out = []
    for m in re.finditer(r"internal_power \(\)", pin):
        g = group(pin, "internal_power ()", m.start())
        when = re.search(r'when : "\((.*?)\)"', g)
        e = []
        for edge in ("rise_power", "fall_power"):
            t = group(g, edge)
            row = [float(x) for x in re.search(r'values \( \\\s*"([^"]*)"', t)[1].split(",")]
            slews = re.search(r'index_1 \("([^"]*)"', t)
            e.append(1000 * (row[[float(x) for x in slews[1].split(",")].index(SLEW)] if slews else row[0]))
        out.append((when[1] if when else "", *e))
    return out


def floor(text: str) -> float:
    """不管数据怎么动，一个周期至少要花多少飞焦：在所有状态里取最省的一个。"""
    return min(r + f for when, r, f in clock_pin(text) if when)


def opensta(ways: list[str]) -> dict[str, dict]:
    """每种写法跑一次 OpenSTA：触发器的功耗（微瓦），和它以为每根线每个周期变几次。"""
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "chip.v").write_text(NETLIST, encoding="utf-8")
    out = {}
    for w in ways:
        _, where, more = WAYS[w]
        (WORK / f"{w}.tcl").write_text(f"""read_liberty {LIB}
read_verilog chip.v
link_design chip
create_clock -name clk -period {1000 / MHZ:g} {where}
set_clock_transition {SLEW} [get_clocks clk]
{more}
foreach p {{pad/A pad/X ff/CLK ff/D}} {{ puts "ACT $p [get_property [get_pins $p] activity]" }}
report_power -digits 6 -instances [get_cells ff]
""", encoding="utf-8")
        p = subprocess.run(["sta", "-no_splash", "-exit", f"{w}.tcl"], cwd=WORK, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        t = p.stdout.decode("utf-8", "replace")
        num = re.search(r"^\s*([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+ff\s*$", t, re.M)
        if not num:
            sys.exit("OpenSTA 没有给出功耗：\n" + t)
        act = {m[1]: float(m[2]) / (MHZ * 1e6) for m in re.finditer(r"^ACT (\S+) (\S+)", t, re.M)}
        out[w] = {"uw": float(num[1]) * 1e6, "act": act}
    return out


def pad(text: str, width: int) -> str:
    """按占的宽度补空格：一个汉字占两格。"""
    return text + " " * (width - sum(2 if ord(c) > 0x2E80 else 1 for c in text))


def chip(design: str, tag: str = "run") -> int:
    """布完线的整颗芯片：约束里写和不写那一句，各报多少；所有触发器加起来的下限是多少。"""
    import chip as flow
    run = HERE / "build" / design / tag
    newest = lambda pat: max(run.glob(pat), key=lambda p: int(p.relative_to(run).parts[0].split("-")[0]), default=None)  # noqa: E731
    net, spef, sdc = newest("*-openroad-fillinsertion/chip_top.nl.v"), newest("*-openroad-rcx/nom/chip_top.nom.spef"), newest("*-openroad-stapostpnr/nom_typ*/resolved.sdc")
    if not (net and spef and sdc):
        sys.exit(f"还没有布完线的 {design}：先运行 make chip D={design}")
    ref = flow.PDK_ROOT / flow.PDK / "libs.ref"
    text = net.read_text(encoding="utf-8")
    libs = [ref / "sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib", ref / "sg13g2_io/lib/sg13g2_io_typ_1p2V_3p3V_25C.lib"]
    libs += [ref / f"sg13g2_sram/lib/{m}_typ_1p20V_25C.lib" for m in sorted(set(re.findall(r"^\s*(RM_IHPSG13_\w+)", text, re.M)))]
    WORK.mkdir(parents=True, exist_ok=True)
    got = {}
    for w, more in (("without", ""), ("with", WAYS["say"][2])):
        (WORK / f"{design}_{w}.tcl").write_text("".join(f"read_liberty {f}\n" for f in libs) + f"read_verilog {net}\nlink_design chip_top\nread_spef {spef}\nsource {sdc}\n{more}\nreport_power -digits 8\n",
                                                encoding="utf-8")
        p = subprocess.run(["sta", "-no_splash", "-exit", f"{design}_{w}.tcl"], cwd=WORK, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        got[w] = {m[1]: float(m[2]) * 1e3 for m in re.finditer(r"^(Sequential|Combinational|Clock|Macro|Pad|Total)\s+(?:[-+\d.eE]+\s+){3}([-+\d.eE]+)", p.stdout.decode("utf-8", "replace"), re.M)}
        if "Total" not in got[w]:
            sys.exit("OpenSTA 没有给出功耗：\n" + p.stdout.decode("utf-8", "replace")[-800:])
    n = len(re.findall(r"^\s*sg13g2_s?df\w+\s", text, re.M))
    low = n * floor(ready()) * MHZ * 1e-6
    print(f"{design}，布完线，{MHZ:g} MHz，单位 mW     不写那一句      写了")
    for k, zh in (("Sequential", "触发器"), ("Clock", "时钟树"), ("Macro", "SRAM 宏"), ("Combinational", "别的逻辑门")):
        if got["with"][k]:
            print(f"  {pad(zh, 34)}{got['without'][k]:8.3f}  {got['with'][k]:8.3f}")
    print(f"  {n:,} 只触发器，每只每个周期至少 {floor(ready()):.1f} fJ，合起来的下限是 {low:.3f} mW")
    return 0


def main(what: str) -> int:
    text = ready()
    if what == "lib":
        print(f"{FF} 的时钟脚，边沿 {SLEW} ns，单位 fJ")
        for when, r, f in clock_pin(text):
            print(f"  {pad(when or '不看状态', 22)} 升 {r:5.1f}   降 {f:5.1f}   一个周期 {r + f:5.1f}")
        return 0
    low = floor(text)
    rows = opensta(list(WAYS))
    if what == "why":
        print("OpenSTA 以为这根线每个周期变几次（时钟应该是 2 次：升一次，降一次）")
        for w, r in rows.items():
            print(f"  {pad(WAYS[w][0], 34)}" + "   ".join(f"{p} {a:.2f}" for p, a in r["act"].items() if p != "ff/D"))
        return 0
    limit = low * MHZ / 1000
    print(f"翻库文件：时钟脚一升一降，最省的状态也要 {low:.1f} fJ。{MHZ:g} MHz 就是 {limit:.3f} µW，一只触发器不可能比这更省")
    bad = 0
    for w, r in rows.items():
        ok = r["uw"] >= limit
        bad += ok == (w == "pin")
        print(f"  {pad(WAYS[w][0], 34)}{r['uw']:7.3f} µW   " + ("说得通" if ok else f"只有下限的 {r['uw'] / limit * 100:.0f} %，不可能"))
    if what == "check":
        print("FAIL  下限没有分出对错" if bad else "PASS  下限抓住了写错的那一种，也只抓住了那一种")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["chip"] and len(sys.argv) == 3:
        sys.exit(chip(sys.argv[2]))
    if sys.argv[1:] not in ([], ["why"], ["lib"], ["check"]):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
