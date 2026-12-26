"""一颗芯片跑完以后的成绩单：多大、多快、多费电，每一项检查过了没有。由 chip.py report 调用。

数字都从那次运行自己留下的文件里取。没有做的检查、做到一半断掉的检查，和没有通过一样算不合格：
Magic 中途被停掉时，留下的是一份空的报告，LibreLane 数一数“0 处错误”就放行了。
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def last(run: Path, part: str) -> Path | None:
    """名字里带 part 的最后一步。"""
    ds = sorted((d for d in run.glob(f"*-{part}*") if d.is_dir()), key=lambda d: int(d.name.split("-")[0]))
    return ds[-1] if ds else None


def metrics(run: Path) -> dict:
    ds = sorted((d for d in run.iterdir() if re.match(r"\d+-", d.name) and (d / "state_out.json").exists()), key=lambda d: int(d.name.split("-")[0]))
    return json.loads((ds[-1] / "state_out.json").read_text(encoding="utf-8"))["metrics"] if ds else {}


def magic_drc(run: Path, m: dict) -> tuple[bool, str]:
    d = last(run, "chip-magicdrc")
    f = d / "reports" / "drc.magic.rpt" if d else None
    if not f or not f.exists():
        return False, "没有做"
    text = f.read_text(encoding="utf-8", errors="replace")
    end = re.search(r"\[INFO\] COUNT: (\d+)", text)
    if not end:
        return False, "报告不完整，Magic 没有跑完"
    n = int(end[1])
    return n == 0, f"{n} 处"


def overlaps(run: Path) -> tuple[bool, str]:
    """抽取电路时两层图形不该叠在一起却叠了。遮挡区（obs…）是抽象视图里的，不是掩模上的图形，不算。"""
    d = last(run, "magic-spiceextraction")
    if not d or not (d / "feedback.txt").exists():
        return False, "没有做"
    kinds = re.findall(r"Illegal overlap between (\w+) and (\w+)", (d / "feedback.txt").read_text(encoding="utf-8", errors="replace"))
    n = sum(1 for a, b in kinds if not a.startswith("obs") and not b.startswith("obs"))
    return n == 0, f"{n} 处（另有 {len(kinds) - n} 处是抽象视图的遮挡区，不算）"


def lvs(run: Path) -> tuple[bool, str]:
    d = last(run, "netgen-lvs")
    f = d / "reports" / "lvs.netgen.rpt" if d else None
    if not f or not f.exists():
        return False, "没有做"
    text = f.read_text(encoding="utf-8", errors="replace")
    ok = "Final result: Circuits match uniquely." in text
    n = re.findall(r"Number of (devices|nets): (\d+)\s*\|Number of \1: (\d+)", text)
    return ok, ("一致" if ok else "对不上") + (f"：{n[-2][1]} 个单元、{n[-1][1]} 根网" if len(n) >= 2 else "")


def memory(run: Path) -> list[tuple[float, float, str]]:
    """每一步的（最多用了多少 GB 内存，多少秒，名字）。"""
    unit = {"B": 1e-9, "KiB": 2 ** 10 / 1e9, "MiB": 2 ** 20 / 1e9, "GiB": 2 ** 30 / 1e9}
    out = []
    for d in run.glob("*-*"):
        if not (d / "runtime.txt").exists():
            continue
        h, mi, s = (d / "runtime.txt").read_text(encoding="utf-8").split(":")
        peak = 0.0
        for f in d.rglob("*.process_stats.json"):       # 有的步骤里面还分几小步，各写各的
            g = re.match(r"([\d.]+)(\w+)", str(json.loads(f.read_text(encoding="utf-8"))["peak_resources"]["memory_rss"]))
            peak = max(peak, float(g[1]) * unit[g[2]])
        out.append((peak, int(h) * 3600 + int(mi) * 60 + float(s), d.name))
    return out


def report(run: Path) -> int:
    m = metrics(run)
    if not m:
        print("还没有跑过")
        return 1
    g = lambda k, d=0: m.get(k, d)  # noqa: E731
    side = g("design__die__area") ** 0.5
    n = g("design__instance__count__macros")
    print(f"  芯片    {side:,.0f} × {side:,.0f} µm = {g('design__die__area') / 1e6:.2f} mm²；焊盘环里面放电路的地方 {g('design__core__area') / 1e6:.2f} mm²")
    print(f"  电路    {g('design__instance__count__stdcell'):,} 个标准单元 {g('design__instance__area__stdcell') / 1e6:.3f} mm²"
          + (f"，{n} 个 SRAM 宏 {g('design__instance__area__macros') / 1e6:.3f} mm²" if n else "") + f"；占了 {g('design__instance__utilization') * 100:.0f} %")
    print(f"  连线    {g('route__wirelength') / 1000:,.0f} mm")
    slow = [v for k, v in m.items() if k.startswith("timing__setup__ws__corner")]
    fast = [v for k, v in m.items() if k.startswith("timing__hold__ws__corner")]
    if slow and fast:
        print(f"  时序    建立时间最少还剩 {min(slow):.2f} ns，保持时间最少还剩 {min(fast):.3f} ns（{len(slow)} 个工艺角里最差的）")
    core = g("chip__core_power")
    print(f"  供电    一共 {g('power__total') * 1000:.1f} mW，内核占 {core * 1000:.1f} mW，也就是 {core / 1.2 * 1000:.1f} mA，从 5 号和 30 号脚进来；"
          f"到最远的单元，电源低 {g('chip__ir_drop__net:VDD') * 1000:.1f} mV，地高 {g('chip__ir_drop__net:VSS') * 1000:.1f} mV")

    def zero(key: str, unit: str = "处") -> tuple[bool, str]:
        return (False, "没有做") if key not in m else (m[key] == 0, f"{m[key]:g} {unit}")

    rows = [
        ("布线的间距和宽度（布线器自己查）", zero("route__drc_errors")),
        ("没有接上的引脚", zero("design__disconnected_pin__count")),
        ("电源网格：每个单元都接到了电源", zero("design__power_grid_violation__count")),
        ("天线效应（OpenROAD）", zero("route__antenna_violation__count")),
        ("天线效应（IHP 的规则文件）", zero("klayout__antenna_error__count")),
        ("建立时间", zero("timing__setup_vio__count")),
        ("保持时间", zero("timing__hold_vio__count")),
        ("两个程序写出的 GDS 逐层比较", zero("design__xor_difference__count")),
        ("设计规则（Magic，只查金属，填充以前）", magic_drc(run, m)),
        ("设计规则（IHP 的规则文件，填充以后）", zero("klayout__drc_error__count")),
        ("额外规则（IHP 的第二份规则文件）", zero("chip__extra_error__count")),
        ("每一层的密度", zero("klayout__density_error__count")),
        ("版图和网表一致（LVS）", lvs(run)),
        ("焊盘之间的通断（电源各自通，信号互相不通）", zero("chip__probe_error__count")),
        ("两层图形不该重叠的地方重叠了", overlaps(run)),
    ]
    w = max(sum(2 if ord(c) > 255 else 1 for c in t) for t, _ in rows)
    for t, (ok, say) in rows:
        print(f"  {'ok  ' if ok else 'FAIL'}  {t}{' ' * (w - sum(2 if ord(c) > 255 else 1 for c in t))}  {say}")
    for key, t in (("design__max_slew_violation__count", "边沿太慢"), ("design__max_cap_violation__count", "负载太重"), ("design__max_fanout_violation__count", "扇出太多")):
        if g(key):
            print(f"  注意  {t}：{g(key)} 处（不算错，看一眼是哪里）")
    mem = memory(run)
    if mem:
        a, b = max(mem), max(mem, key=lambda x: x[1])
        print(f"  工具一共跑了 {sum(x[1] for x in mem) / 60:.0f} 分钟；最费时间的是 {b[2]}（{b[1] / 60:.1f} 分钟），最费内存的是 {a[2]}（{a[0]:.1f} GB）")
    bad = sum(1 for _, (ok, _) in rows if not ok)
    print(f"{'FAIL' if bad else 'PASS'}  {len(rows)} 项检查" + (f"，{bad} 项没有通过" if bad else "，全部通过"))
    return 1 if bad else 0
