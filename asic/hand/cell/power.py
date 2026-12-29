#!/usr/bin/env python3
"""布完线以后有多耗电：带着布线的延迟仿真，数每根线真的翻了几次，再让 OpenSTA 算。100 MHz，典型工艺角。

    python3 power.py rf 版图名 …       寄存器堆：喂处理器跑 sort、crc 两个程序时记下来的读写（../place/rec/trace_*.txt），谁做的都用同一份
    python3 power.py mul 版图名 …      乘法器：同一串随机数

读出来的值同时和 RTL 比，不一样就报错。
乘法器那一项列两个数。工厂和我们量单元内部能量的办法不完全一样（fa_1 差一成多），所以 fa_1 另外用自己的程序量一遍：
“自己量的”那一列，两种全加器用的是同一把尺子。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import own
import cellnet as C
import judge as J
import pnr
import rf_check as F

HERE = Path(__file__).resolve().parent
PLACE = HERE.parent / "place"
B = HERE / "build" / "power"
FA = "sky130_fd_sc_hd__fa_1"


def sdf(d: Path, w: Path, top: str) -> Path:
    out = w / "tt.sdf"
    out.unlink(missing_ok=True)
    clock = "create_clock -name c -period 10 [get_ports clk]\nset_propagated_clock [get_clocks c]\n" if top.startswith("rf") else ""
    (w / "sdf.tcl").write_text(f"read_liberty {C.LIB['tt']}\nread_verilog {d / 'out.v'}\nlink_design {top}\nread_spef {d / 'net.spef'}\n{clock}set_input_transition 0.1 [all_inputs]\nset_load 0.005 [all_outputs]\n"
                               f"write_sdf -include_typ -no_timestamp -no_version {out.name}\nexit\n", encoding="utf-8")
    log = F.sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", "sdf.tcl"], w)
    if not out.exists():
        sys.exit("OpenSTA 没有写出 SDF：\n" + log[-600:])
    if (d / "out.v").read_text(encoding="utf-8").count("hand__rf4r2_1") or "einvn" in (d / "out.v").read_text(encoding="utf-8"):
        F.shared(out)
    F.ports(out)
    return out


def run(w: Path, top: str, net: Path, tb: Path, tops: str, defs: list[str]) -> str:
    F.models(net, w / "cells.v")
    (w / "p.vvp").unlink(missing_ok=True)
    said = F.sh(["iverilog", "-g2012", "-gspecify", "-ginterconnect", "-Tmax", *defs, "-s", tops, "-o", "p.vvp", "cells.v", net, tb], w)
    if not (w / "p.vvp").exists():                                             # 错误正好是 256 的倍数时，返回值是 0
        sys.exit("iverilog 没有编译成功：\n" + said[-800:])
    out = F.sh(["vvp", "-n", "p.vvp"], w)
    lost = [x for x in out.split("\n") if re.search("SDF (ERROR|WARNING)", x) and not re.search(":(7|9): Chosen value not defined|negative HOLD limit", x)]
    if lost or "DONE" not in out:
        sys.exit(f"{w.name}：仿真没有跑完，或者 SDF 有 {len(lost)} 行没有用上\n" + "\n".join(lost[:3]) + out[-300:])
    return out


def sta(w: Path, d: Path, top: str, scope: str, lib: Path, tag: str) -> dict:
    clock = "create_clock -name c -period 10 [get_ports clk]\nset_propagated_clock c\n" if top.startswith("rf") else "create_clock -name c -period 10\n"
    (w / f"{tag}.tcl").write_text(f"read_liberty {lib}\nread_verilog {d / 'out.v'}\nlink_design {top}\nread_spef {d / 'net.spef'}\n{clock}set_input_transition 0.1 [all_inputs]\nset_load 0.005 [all_outputs]\n"
                                  f"read_vcd -scope {scope} p.vcd\nreport_activity_annotation\nreport_power\nexit\n", encoding="utf-8")
    log = F.sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", f"{tag}.tcl"], w)
    (w / f"{tag}.log").write_text(log, encoding="utf-8")
    if re.search(r"Warning (1253|1311)", log):
        sys.exit(f"{lib.name}：有的表 OpenSTA 没有读进去，算出来会偏小\n" + re.search(r"Warning (?:1253|1311).*", log)[0])
    m = re.search(r"^Total\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", log, re.M)
    return dict(zip(("internal", "switching", "leak", "total"), (1e6 * float(x) for x in m.groups())))


def clean(vcd: Path) -> int:
    """x 和 z 不算翻转。位线换字的那几皮秒，逻辑仿真里没有人驱动（z）或者两个一起驱动（x），后面的选择器也跟着变成 x；
    真的线靠电容保持原来的电平（见 robust.py overlap）。OpenSTA 却把 0→x→0 数成两次翻转，寄存器堆的功耗会多算一倍多。
    所以每一位遇到 x、z 就保持上一个 0 或 1，没有变化的行删掉。→ 删了几行"""
    out, last, gone = [], {}, 0
    for line in vcd.read_text(encoding="utf-8").split("\n"):
        if line[:1] in ("0", "1", "x", "z") and line[1:].strip():
            k, v = line[1:].strip(), line[0]
            old = last.get(k)
            v = old if v in "xz" and old is not None else v
            if v == old:
                gone += 1
                continue
            last[k] = v
            line = v + k
        elif line[:1] == "b":
            v, k = line[1:].split()
            old = last.get(k)
            if old is not None:
                v = v.rjust(len(old), v[0] if v[0] in "xz" else "0") if len(v) < len(old) else v
                v = "".join(a if b in "xz" else b for a, b in zip(old.rjust(len(v), "0"), v))
                if v == old:
                    gone += 1
                    continue
            last[k] = v
            line = f"b{v} {k}"
        out.append(line)
    vcd.write_text("\n".join(out), encoding="utf-8")
    return gone


def count(d: Path, vcd: Path, top: str) -> tuple[float, float]:
    """不靠 OpenSTA，自己再算一遍“连线、负载”那一列：每根线翻了几次 × ½CV²，C 是提取的连线加上接着的输入脚。一根线只算一次，不管它有几个驱动。
    → (全部的线, 其中由整块的输入脚直接推的线)，µW。OpenSTA 把一根线记在推它的单元名下，后面这一种没有单元推，它就不算。"""
    m = C.read(d / "out.v", top)
    cap: dict = {}
    for c in m["cells"].values():
        pins = {p["name"]: p for p in C.SHORT[c["type"].replace("sky130_fd_sc_hd__", "")]["pins"]}
        for q, (b, *_) in c["connections"].items():
            cap[b] = cap.get(b, 0.0) + 1000 * (pins[q]["capacitance"] or 0.0)
    for p in m["ports"].values():
        if p["direction"] == "output":
            for b in p["bits"]:
                cap[b] = cap.get(b, 0.0) + 5.0
    spef = (d / "net.spef").read_text(encoding="utf-8")
    names = dict(re.findall(r"^(\*\d+) (\S+)$", spef, re.M))
    wire = {names.get(a, a).replace("\\", ""): 1000 * float(c) for a, c in re.findall(r"^\*D_NET (\S+) (\S+)", spef, re.M)}
    if "*C_UNIT 1 PF" not in spef:
        sys.exit("SPEF 的电容单位不是 pF")
    total: dict = {}
    for n, x in m["netnames"].items():
        n = n.lstrip("\\")
        for i, b in enumerate(x["bits"]):
            k = n if len(x["bits"]) == 1 else f"{n}[{i}]"
            if k in wire:
                total[k] = wire[k] + cap.get(b, 0.0)
    ids, last, flips, t = {}, {}, {}, [None, 0]
    for line in vcd.read_text(encoding="utf-8").split("\n"):
        if line.startswith("$var"):
            _, _, w, k, ref, *_ = line.split()
            ids.setdefault(k, (ref.lstrip("\\"), int(w)))
        elif line[:1] == "#":
            t = [int(line[1:]) if t[0] is None else t[0], int(line[1:])]
        elif line[:1] in ("0", "1") or line[:1] == "b":
            v, k = line[1:].split() if line[0] == "b" else (line[0], line[1:].strip())
            ref, w = ids[k]
            v, old = v.rjust(w, "0"), last.get(k)
            for i, (a, b) in enumerate(zip(reversed(old or v), reversed(v))):
                if a != b and a in "01" and b in "01":
                    x = ref if w == 1 else f"{ref}[{i}]"
                    flips[x] = flips.get(x, 0) + 1
            last[k] = v
    ns = (t[1] - t[0]) / 1000
    power = {k: 0.5 * total.get(k, 0.0) * 1.8 ** 2 * n / ns for k, n in flips.items()}
    ports = {n.lstrip("\\") for n, p in m["ports"].items() if p["direction"] == "input"}
    return sum(power.values()), sum(x for k, x in power.items() if k.split("[")[0] in ports)


def ours() -> Path:
    """合并的 .lib，里面的 fa_1 换成自己量的一份。"""
    import char
    import liberty
    import yard
    f, area = HERE / "data/fa_1_tt.json", 20.0192
    if not f.exists():
        ins, func = yard.FUNC["fa_1"]
        m = char.comb("fa_1", func, ins, "tt")
        short = lambda x: [short(y) for y in x] if isinstance(x, list) else {k: short(y) for k, y in x.items()} if isinstance(x, dict) else float(f"{x:.4g}") if isinstance(x, float) else x
        f.write_text(json.dumps(short(m), separators=(",", ":")) + "\n", encoding="utf-8")
    m = json.loads(f.read_text(encoding="utf-8")) | {"cell": FA}
    new = "\n".join(liberty.cell(m, area, {"A": "in", "B": "in", "CIN": "in", "COUT": "out", "SUM": "out"}, {}, {"COUT": "(A&B)|(CIN&(A|B))", "SUM": "A^B^CIN"}))
    t = Path(C.LIB["tt"]).read_text(encoding="utf-8")
    a = t.index(f'cell ("{FA}")')
    k, depth = t.index("{", a), 0
    for k in range(k, len(t)):
        depth += {"{": 1, "}": -1}.get(t[k], 0)
        if not depth:
            break
    out = B / "ours.lib"
    t = (t[:a] + t[k + 1:]).rstrip()                                           # 新的一份放在最后：表格模板在自己的单元前面，放早了 OpenSTA 找不到模板，整张表当作没有
    out.write_text(t[:t.rindex("}")] + new + "\n}\n", encoding="utf-8")
    return out


def rf(names: list[str]) -> int:
    bad, progs = 0, ("sort", "crc")
    want = {}
    for p in progs:
        w = B / "rtl"
        w.mkdir(parents=True, exist_ok=True)
        F.sh(["iverilog", "-g2012", "-DDUT=regfile #(.BYPASS (1'b1))", f'-DTRACE="{PLACE / f"rec/trace_{p}.txt"}"', '-DOUT="p.out"', '-DVCD="p.vcd"', "-s", "tb_rf_power", "-o", f"{p}.vvp", F.RTL, PLACE / "tb/tb_rf_power.sv"], w)
        F.sh(["vvp", "-n", f"{p}.vvp"], w)
        want[p] = (w / "p.out").read_text(encoding="utf-8")
    by_input: list[float] = []
    print(f"{'µW，100 MHz':<17}" + "".join(f"{p:>8}{'单元里':>7}{'连线、负载':>8}{'（OpenSTA）':>10}" for p in progs))
    for n in names:
        d, w, row = pnr.OUT / n, B / n, ""
        w.mkdir(parents=True, exist_ok=True)
        s = sdf(d, w, "rf_hand")
        for p in progs:
            run(w, "rf_hand", d / "out.v", PLACE / "tb/tb_rf_power.sv", "tb_rf_power", ["-DDUT=rf_hand", f'-DSDF="{s}"', f'-DTRACE="{PLACE / f"rec/trace_{p}.txt"}"', '-DOUT="p.out"', '-DVCD="p.vcd"'])
            if (w / "p.out").read_text(encoding="utf-8") != want[p]:
                bad += 1
                print(f"FAIL  {n}：跑 {p} 时读出的值和 RTL 不一样")
            clean(w / "p.vcd")
            r = sta(w, d, "rf_hand", "tb_rf_power/dut", Path(C.LIB["tt"]), p)
            wires, inputs = count(d, w / "p.vcd", "rf_hand")                     # 位线有两个驱动，OpenSTA 把它的电容算了两遍，这里一根线只算一遍；没有这种线的版图，两列应当一样
            row += f"{r['internal'] + wires + r['leak']:>8.0f}{r['internal']:>9.0f}{wires:>11.0f}{r['switching']:>12.0f}"
            by_input.append(inputs)
        print(f"{n:<18}{row}", flush=True)
    print(f"“连线、负载”里，输入脚直接推的线占 {min(by_input):.0f} 到 {max(by_input):.0f} µW；OpenSTA 不算这些线，有几个驱动的线又重复算")
    print("FAIL" if bad else "PASS  读出来的值全部和 RTL 相同")
    return bad


def mul(names: list[str]) -> int:
    bad, lib = 0, ours()
    print(f"{'µW，每 10 ns 一对随机数':<26}{'.lib 里的数':>8}{'自己量的':>8}{'其中单元里':>9}{'连线、负载':>8}   每根线平均翻几次")
    for n in names:
        d, w = pnr.OUT / n, B / n
        w.mkdir(parents=True, exist_ok=True)
        top = re.search(r"^link_design (\S+)", (d / "run.tcl").read_text(encoding="utf-8"), re.M)[1]
        out = run(w, top, d / "out.v", HERE / "tb/tb_power_mul.sv", "tb_power_mul", [f"-DDUT={top}", f'-DSDF="{sdf(d, w, top)}"'])
        wrong = int(re.search(r"算错 (\d+) 次", out)[1])
        bad += wrong
        clean(w / "p.vcd")
        a, b = (sta(w, d, top, "tb_power_mul/dut", x, t) for x, t in ((Path(C.LIB["tt"]), "lib"), (lib, "ours")))
        vcd = (w / "p.vcd").read_text(encoding="utf-8")
        nets = len(re.findall(r"^\$var", vcd, re.M))
        flips = len(re.findall(r"^[01]\S+$", vcd, re.M)) / 990 / nets
        print(f"{n:<28}{a['total']:>9.0f}{b['total']:>12.0f}{b['internal']:>13.0f}{b['switching']:>12.0f}{flips:>16.2f}" + (f"   FAIL 算错 {wrong} 次" if wrong else ""), flush=True)
        (w / "p.vcd").unlink()
    print("FAIL" if bad else "PASS  乘积全部正确")
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("rf", "mul"):
        sys.exit(__doc__)
    sys.exit(bool({"rf": rf, "mul": mul}[a[0]](a[1:])))
