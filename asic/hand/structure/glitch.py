"""布完线的几块各用多少电，毛刺也算：每 10 ns 换一组随机输入，带着提取出来的延迟仿真，数每根线真的翻了几次，再让 OpenSTA 算。

    python3 glitch.py          S 盒、CRC 和计数器，各方在 layout.py 里 LOOK 那个时间以内最好的一块（一两分钟，要先做过版图）

两个数一起看：
    没有毛刺      每个周期只比较最后稳定下来的值，变了算翻一次。统计推算功耗的工具看到的就是这个世界
    算上毛刺      同一个周期里，输入到得有先有后，线会来回翻几次，每一次都要用电
延迟是 OpenSTA 按提取的电阻电容写成的 SDF，仿真用 Icarus。比门的延迟还短的脉冲会被门吃掉。仿真的结果每个周期都和正确答案比。
计数器没有数据输入，让它转整整一圈；时钟脚和触发器内部用的电也算在里面。
"""
from __future__ import annotations

import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib"), str(HERE.parents[1] / "power")]
import cellnet as C  # noqa: E402
import cellsim  # noqa: E402
import compare as K  # noqa: E402
import judge as J  # noqa: E402
import layout as L  # noqa: E402
import pnr  # noqa: E402
import sbox  # noqa: E402
from env import tool_env  # noqa: E402

TURN = 990                                                       # 数几个周期；计数器数一圈
SKIP, NS = 10, 10                                                # 头几个周期不算；每个周期几 ns
WORK = C.ROOT / "asic/hand/build/structure/glitch"
WHAT = {"sbox": ({"x": 8}, "y", 8, lambda v: sbox.SBOX[v["x"]]), "crc32": ({"crc": 32, "data": 32}, "next", 32, lambda v: K.crc_next(32)(v["crc"], v["data"])),
        "tick": ({"rst": 1}, "tick", 1, None)}


def sh(cmd: list, cwd: Path) -> str:
    r = subprocess.run([str(x) for x in cmd], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit(f"{cmd[0]} 出错：\n" + (r.stdout + r.stderr)[-1500:])
    return r.stdout + r.stderr


def sdf(d: Path, w: Path, top: str) -> None:
    out = w / "tt.sdf"
    out.unlink(missing_ok=True)
    (w / "sdf.tcl").write_text(f"read_liberty {C.LIB['tt']}\nread_verilog {d / 'out.v'}\nlink_design {top}\nread_spef {d / 'net.spef'}\nset_input_transition {C.PDK['slew']} [all_inputs]\n"
                               f"set_load {C.PDK['load_ff'] / 1000} [all_outputs]\nwrite_sdf -include_typ -no_timestamp -no_version tt.sdf\nexit\n", encoding="utf-8")
    log = sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", "sdf.tcl"], w)
    if not out.exists():
        sys.exit("OpenSTA 没有写出 SDF：\n" + log[-600:])
    # 输入端口是一根向量时，Icarus 只收下每一位的第一段线的延迟。每只脚只有一个来源，所以把线的延迟加进单元从这只脚出发的延迟，总数不变
    text = re.sub(r"^  \(TIMINGCHECK\n.*?^  \)\n", "", out.read_text(encoding="utf-8"), flags=re.M | re.S)      # 建立、保持时间这里不查，模型里也没有
    wire = re.compile(r"^ *\(INTERCONNECT (\S+) (\S+)/(\S+) \([\d.]*:[\d.]*:([\d.]*)\)(?: \([\d.]*:[\d.]*:([\d.]*)\))?\)\n", re.M)
    late = {(m[2], m[3]): (float(m[4] or 0), float(m[5] or m[4] or 0)) for m in wire.finditer(text)}
    text = wire.sub("", text)

    def block(m: re.Match) -> str:
        inst = (re.search(r"\(INSTANCE (\S+)\)", m[0]) or [0, ""])[1]

        def arc(a: re.Match) -> str:
            t = max(late.get((inst, a[2]), (0.0, 0.0)))
            return a[1] + " ".join(f"({x:.4f}:{x:.4f}:{x:.4f})" for x in (float(a[3] or 0) + t, float(a[4] or 0) + t))
        return re.sub(r"(\(IOPATH (?:\((?:posedge|negedge) )?(\w+)\)? \S+ )\([\d.]*:[\d.]*:([\d.]*)\) \([\d.]*:[\d.]*:([\d.]*)\)", arc, m[0])
    out.write_text(re.sub(r"^ \(CELL\n.*?^ \)\n", block, text, flags=re.M | re.S), encoding="utf-8")


def simulate(name: str, d: Path, w: Path) -> tuple[dict, dict]:
    """返回 ({线: 翻了几次}, {线: 只看稳定下来的值，翻了几次})，都是每个周期的平均。"""
    ports, out, wide, func = WHAT[name]
    top, r, tick = K.STORIES[name][1], random.Random(11), name == "tick"
    N = SKIP + 1 + (K.N if tick else TURN)
    v = [{"rst": int(i == 0)} for i in range(N)] if tick else [{k: r.getrandbits(b) for k, b in ports.items()} for _ in range(N)]
    want = [int(i > 0 and i % K.N == 0) for i in range(N)] if tick else [func(q) for q in v]
    hexa = lambda b: (b + 3) // 4                                                                # noqa: E731
    (w / "in.hex").write_text("\n".join("_".join(f"{q[k]:0{hexa(b)}x}" for k, b in ports.items()) for q in v) + "\n", encoding="utf-8")
    (w / "want.hex").write_text("\n".join(f"{q:0{hexa(wide)}x}" for q in want) + "\n", encoding="utf-8")
    bits = sum(ports.values())
    (w / "tb.sv").write_text(f"""`timescale 1ns / 1ps
module tb;
    logic [{bits - 1}:0] v[{N}], x = '0;
    logic [{wide - 1}:0] want[{N}];
    wire  [{wide - 1}:0] y;
    int bad = 0;
    logic clk = 0;
    supply1 VPWR; supply0 VGND;
    {top} dut (.{out}(y), {', '.join(f'.{k}(x[{sum(list(ports.values())[i + 1:]) + b - 1}:{sum(list(ports.values())[i + 1:])}])' for i, (k, b) in enumerate(ports.items()))}{', .clk(clk)' if tick else ''}, .VPWR(VPWR), .VGND(VGND));
    initial begin
        $sdf_annotate("tt.sdf", dut);
        $readmemh("in.hex", v);
        $readmemh("want.hex", want);
        #{NS};
        for (int i = 0; i < {N}; i++) begin
            if (i == {SKIP}) begin $dumpfile("p.vcd"); $dumpvars(1, dut); end
            clk = 1;
            #0.5 x = v[i];                       // 时钟沿过后半个 ns 才换输入
            #{NS / 2 - 0.5} clk = 0;
            #{NS / 2 - 0.001} if (y !== want[i]{' && i > 0' if tick else ''}) bad++;
            #0.001;
        end
        $display("DONE %0d", bad);
        $finish(0);
    end
endmodule
""", encoding="utf-8")
    cellsim.write(d / "out.v", w / "cells.v")
    (w / "p.vvp").unlink(missing_ok=True)
    said = sh(["iverilog", "-g2012", "-gspecify", "-ginterconnect", "-Tmax", "-s", "tb", "-o", "p.vvp", "cells.v", d / "out.v", "tb.sv"], w)
    if not (w / "p.vvp").exists():
        sys.exit("iverilog 没有编译成功：\n" + said[-800:])
    said = sh(["vvp", "-n", "p.vvp"], w)
    lost = [x for x in said.split("\n") if re.search("SDF (ERROR|WARNING)", x) and "Chosen value not defined" not in x]
    if lost or "DONE 0\n" not in said + "\n":
        sys.exit(f"FAIL  {d.name}：SDF 有 {len(lost)} 行没有用上，或者有的周期结果不对\n" + "\n".join(lost[:3]) + said[-300:])
    ids, val, flips, still, base, last = {}, {}, {}, {}, None, None
    for line in (w / "p.vcd").read_text(encoding="utf-8").split("\n"):
        if line.startswith("$var"):
            _, _, n, k, ref, *_ = line.split()
            ids.setdefault(k, (ref.lstrip("\\"), int(n)))
        elif line[:1] == "#":
            t = int(line[1:]) // (NS * 1000)                     # 第几个周期
            if last is not None and t != last:                   # 上一个周期结束了：和再上一个周期结束时的值比
                if base is not None:
                    for k, x in val.items():
                        still[k] = still.get(k, 0) + (x != base[k])
                base = dict(val)
            last = t
        elif line[:1] in ("0", "1") or line[:1] == "b":
            x, k = line[1:].split() if line[0] == "b" else (line[0], line[1:].strip())
            ref, n = ids[k]
            for i, a in enumerate(reversed(x.rjust(n, "0"))):
                q = ref if n == 1 else f"{ref}[{i}]"
                if q in val and val[q] != a and base is not None:
                    flips[q] = flips.get(q, 0) + 1
                val[q] = a
    for k, x in val.items():                                     # 最后一个周期
        still[k] = still.get(k, 0) + (x != base[k])
    cyc = N - SKIP - 1                                           # 第一个周期只用来垫底
    val.pop("clk", None)                                         # 时钟交给 create_clock
    return {k: flips.get(k, 0) / cyc for k in val}, {k: still[k] / cyc for k in val}


def power(d: Path, w: Path, top: str, flips: dict, tag: str) -> float:
    """每只输出脚的翻转写成 set_power_activity，OpenSTA 查库里的功耗表，加上提取出来的连线。"""
    m = C.read(d / "out.v", top)
    name = {b: (k if len(x["bits"]) == 1 else f"{k}[{i}]") for k, x in m["netnames"].items() for i, b in enumerate(x["bits"])}
    act = [f"set_power_activity -input_ports [get_ports {{{k if len(p['bits']) == 1 else f'{k}[{i}]'}}}] -density {flips[k if len(p['bits']) == 1 else f'{k}[{i}]'] / NS:.6g} -duty 0.5"
           for k, p in m["ports"].items() if p["direction"] == "input" and k not in ("clk", "VPWR", "VGND") for i in range(len(p["bits"]))]
    for i, c in m["cells"].items():
        for q in C.OUTS[C.INFO[c["type"]]["short"]]:
            for b in c["connections"].get(q, []):
                act.append(f"set_power_activity -pins [get_pins {{{i}/{q}}}] -density {flips[name[b]] / NS:.6g} -duty 0.5")
    (w / f"{tag}.tcl").write_text(f"read_liberty {C.LIB['tt']}\nread_verilog {d / 'out.v'}\nlink_design {top}\nread_spef {d / 'net.spef'}\n{clock(top)}set_input_transition {C.PDK['slew']} [all_inputs]\n"
                                  f"set_load {C.PDK['load_ff'] / 1000} [all_outputs]\n" + "\n".join(act) + "\nreport_activity_annotation\nreport_power\nexit\n", encoding="utf-8")
    return total(sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", f"{tag}.tcl"], w))


def clock(top: str) -> str:
    return f"create_clock -name c -period {NS}" + (" [get_ports clk]" if top == "tick" else "") + "\n"


def total(log: str) -> float:
    return 1e6 * float(re.search(r"^Total\s+\S+\s+\S+\s+\S+\s+(\S+)", log, re.M)[1])


def by_vcd(d: Path, w: Path, top: str) -> float:
    """对账：同一个波形文件，让 OpenSTA 自己去数。"""
    (w / "vcd.tcl").write_text(f"read_liberty {C.LIB['tt']}\nread_verilog {d / 'out.v'}\nlink_design {top}\nread_spef {d / 'net.spef'}\n{clock(top)}set_input_transition {C.PDK['slew']} [all_inputs]\n"
                               f"set_load {C.PDK['load_ff'] / 1000} [all_outputs]\nread_vcd -scope tb/dut p.vcd\nreport_power\nexit\n", encoding="utf-8")
    return total(sh([J.STA if J.STA.exists() else J.VENV_STA, "-no_splash", "-exit", "vcd.tcl"], w))


def main() -> int:
    print(f"每 {NS} ns 一组随机输入，{TURN} 组；计数器转一圈，{K.N} 个周期。µW")
    for name in WHAT:
        rows = json.loads((HERE / f"data/layout_{name}.json").read_text(encoding="utf-8"))["rows"]
        print(f"{K.STORIES[name][0]}，{L.LOOK[name]} ps 以内最好的几块\n   没有毛刺   算上毛刺   每个周期翻几次")
        first = None
        for side, say in L.SIDES.items():
            r = L.best(rows, side, L.LOOK[name])
            if not r:
                continue
            d, w = pnr.OUT / r["name"], WORK / r["name"]
            w.mkdir(parents=True, exist_ok=True)
            top = K.STORIES[name][1]
            sdf(d, w, top)
            flips, still = simulate(name, d, w)
            calm, real, again = power(d, w, top, still, "calm"), power(d, w, top, flips, "real"), by_vcd(d, w, top)
            if abs(again / real - 1) > 0.02:
                sys.exit(f"FAIL  {r['name']}：自己数的 {real:.0f} µW，OpenSTA 从波形里数的 {again:.0f} µW")
            first = first or (calm, real)
            print(f"  {calm:>8.0f}   {real:>8.0f}   {sum(still.values()):>5.0f} → {sum(flips.values()):<5.0f}  {say}" + ("" if real == first[1] else f"：{100 * (calm / first[0] - 1):+.0f}% → {100 * (real / first[1] - 1):+.0f}%"), flush=True)
            (w / "p.vcd").unlink()
    print("PASS  每个周期的结果都对；OpenSTA 自己从波形里数，得到同样的功耗")
    return 0


if __name__ == "__main__":
    sys.exit(main())
