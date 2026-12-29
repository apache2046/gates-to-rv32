"""手工的核凭什么说没有改错。每一项都能单独跑，也都试过放一个错误进去、看它报不报。

    python3 verify.py forward            证明：正在写的那个字，读口这时绝不会用到（约束里那条 false path 的依据）
    python3 verify.py regfile            证明：锁存器搭的寄存器堆和“触发器加旁路”的写法，每个周期末尾读出来一样
    python3 verify.py alu                证明：给工具的那份 ALU（rtl_tool/alu.sv）和 cpu/common/alu.sv 等价
    python3 verify.py count              证明：一个单元一个单元点名的计数器（cells/）和照平常写法的（rtl2/）每个周期都一样
    python3 verify.py order              证明：写成 RTL、只留住次序的寄存器堆（cells/regfile_order.sv）和一个单元一个单元搭的那份等价
    python3 verify.py same               证明三件事（same.py）：改过的核（rtl2/）和课程原来的核，引脚上永远一样，没有周期数的限制；
                                         综合完的网表就是 rtl2/ 里写的那个电路；手工的寄存器堆就是 cpu/common/regfile.sv
    python3 verify.py lec 甲.v 乙.v      两份网表是不是同一个电路（时钟树、存储门先化成一样的写法）
    python3 verify.py layout 名字        布线以后的网表和布线以前的等价（触发器按名字配对，SAT），再和原来的 RTL 并排跑 101 个程序
    python3 verify.py stored 名字        data/nets/ 里存着的一份版图，不用重做就能证明：它和综合完的网表是同一个电路
    python3 verify.py spoil 名字         在那份网表里各改坏一处，上面的证明必须报错
    python3 verify.py sim 名字           那份版图的网表和原来的 RTL 并排跑官方测试和示例程序；加 all 再跑 40 个随机程序
    python3 verify.py bugs               把 bugs/ 里的错误一个一个放进去，上面的检查应当全部报错
处理器自己的测试在 cpu.py：官方指令测试、随机程序、三份形式验证。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "tools"), str(ROOT / "asic/hand/lib")]
import cpu  # noqa: E402
from env import tool_env  # noqa: E402

B = HERE / "build" / "verify"


def sby(tag: str, files: list[Path], top: str, read: str, depth: int, more: str = "", extra: dict[str, str] | None = None) -> tuple[bool, str]:
    """k 步归纳。files：源文件；extra：{文件名: 内容}，当场写出来的。"""
    d = B / tag
    d.mkdir(parents=True, exist_ok=True)
    names = []
    for f in files:
        (d / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        names.append(f.name)
    for n, t in (extra or {}).items():
        (d / n).write_text(t, encoding="utf-8")
        names.append(n)
    (d / "p.sby").write_text("\n".join(["[options]", "mode prove", f"depth {depth}", *(more.split("\n") if more else []), "[engines]", "smtbmc bitwuzla", "[script]",
                                        *(f"read_verilog -formal -sv {read} {n}" for n in names), f"prep -top {top}", "memory_map", "opt -fast", "[files]", *names]) + "\n", encoding="utf-8")
    r = subprocess.run(["sby", "-f", "p.sby"], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if "DONE (PASS" in r.stdout:
        return True, "归纳法成立"
    m = re.search(r"[Aa]ssert failed in (\S+): (\S+)", r.stdout)
    return False, f"找到反例：{m[2]}" if m else "没有证出来：" + r.stdout.strip()[-400:]


def forward(folder: Path = HERE / "rtl2", swap: dict[str, Path] | None = None) -> tuple[bool, str]:
    files = [(swap or {}).get(f.name, f) for f in cpu.files(folder, gate=False)]
    return sby("forward", files, "core_trap", "-DNO_GATE", 4)


PAIR = """// 每走一步是半个周期。写口、读口的输入只在上升沿以后变一次。
module fv_pair (input logic we_in, input logic [4:0] wa_in, ra1_in, ra2_in, input logic [31:0] wd_in);
    logic clk = 1'b1;
    logic we; logic [4:0] wa, ra1, ra2; logic [31:0] wd, a1, a2, b1, b2;
    logic [1023:0] sa, sb;
    always_ff @($global_clock) begin
        clk <= !clk;
        if (!clk) begin we <= we_in; wa <= wa_in; ra1 <= ra1_in; ra2 <= ra2_in; wd <= wd_in; end
    end
    regfile_ff    u_a (.clk, .we, .waddr (wa), .wdata (wd), .raddr1 (ra1), .rdata1 (a1), .raddr2 (ra2), .rdata2 (a2), .st (sa));
    regfile_latch u_b (.clk, .we, .waddr (wa), .wdata (wd), .raddr1 (ra1), .rdata1 (b1), .raddr2 (ra2), .rdata2 (b2), .st (sb));
    logic once = 1'b0;
    always_ff @($global_clock) once <= 1'b1;
    always_comb if (once && !clk) assert (a1 == b1 && a2 == b2);
    for (genvar i = 1; i < 32; i++) begin : g           // 存的值也相同；clk 为低时，锁存器比触发器早半个周期拿到新值
        always_comb if (once) assert (sb[32 * i +: 32] == ((!clk && we && wa == i) ? wd : sa[32 * i +: 32]));
                    else      assume (sb[32 * i +: 32] == sa[32 * i +: 32]);
    end
endmodule
"""


def regfile(source: Path = HERE / "rtl/regfile.sv") -> tuple[bool, str]:
    t = source.read_text(encoding="utf-8")
    port = lambda s, n: s.replace("module regfile #", f"module {n} #").replace("    output logic [31:0] rdata2\n);", "    output logic [31:0] rdata2,\n    output logic [1023:0] st\n);")
    ff = re.sub(r"`else.*?`endif\nendmodule", "    for (genvar i = 0; i < 32; i++) begin : g_st assign st[32 * i +: 32] = regs[i]; end\nendmodule", t.replace("`ifdef NO_GATE", ""), count=1, flags=re.S)
    ff = port(ff[:ff.index("// 锁存器的开门信号")], "regfile_ff")
    la = re.sub(r"`ifdef NO_GATE.*?`else\n", "", t, count=1, flags=re.S)
    la = la.replace("`ifndef SYNTHESIS", "`ifdef NEVER").replace("        assign gate_n =", "        assign st[32 * w +: 32] = q;\n        assign gate_n =", 1)
    k = la.index("`endif\nendmodule", la.index("rdata2 | rd2[i]"))
    la = port(la[:k] + "    assign st[31:0] = 32'd0;\n" + la[k + 7:], "regfile_latch")
    return sby("regfile", [], "fv_pair", "", 4, "multiclock on", {"ff.sv": ff, "latch.sv": la, "pair.sv": PAIR})


def alu() -> tuple[bool, str]:
    import netcmp
    B.mkdir(parents=True, exist_ok=True)
    x = [netcmp.prepare(ROOT, f"cpu/common/alu_pkg.sv {f}", B / f"alu_{k}.json", None, "alu") for k, f in (("a", "cpu/common/alu.sv"), ("b", "asic/hand/soc/rtl_tool/alu.sv"))]
    ok, msg = netcmp.compare(ROOT, B / "alu", *x)
    return ok, "；".join(msg)


GATES = {"inv_1": ("A", "!A"), "inv_2": ("A", "!A"), "nand2_1": ("A, B", "!(A && B)"), "nor2_1": ("A, B", "!(A || B)"), "o21ai_1": ("A1, A2, B1", "!((A1 || A2) && B1)"),
         "a21oi_1": ("A1, A2, B1", "!((A1 && A2) || B1)"), "o22ai_1": ("A1, A2, B1, B2", "!((A1 || A2) && (B1 || B2))")}
COUNT = """module fv_count (input logic clk);
    for (genvar g = 0; g < 4; g++) begin : g_w                      // 处理器里用到的四种段长
        localparam int W = g == 0 ? 4 : g == 1 ? 8 : g == 2 ? 12 : 32;
        (* anyseq *) logic en, load; (* anyseq *) logic [W-1:0] dx;
        logic [W-1:0] a, b; logic fa, fb;
        count_rtl   #(W) u_a (.clk, .en, .load, .dx, .q (a), .full (fa));
        count_named #(W) u_b (.clk, .en, .load, .dx, .q (b), .full (fb));
        logic once = 1'b0;
        always_ff @(posedge clk) once <= 1'b1;
        always_comb if (once) assert (a == b && fa == fb); else assume (a == b);
    end
endmodule
"""


def count(source: Path = HERE / "cells/count_seg_sky130.sv") -> tuple[bool, str]:
    """从同一个数出发，不管使能、装入、装什么，两份永远数得一样：归纳法，没有周期数的限制。"""
    a = (HERE / "rtl2/count_seg.sv").read_text(encoding="utf-8").replace("module count_seg ", "module count_rtl ")
    b = source.read_text(encoding="utf-8").replace("module count_seg ", "module count_named ")
    lib = "".join(f"module sky130_fd_sc_hd__{n} (input logic {p}, output logic Y);\n    assign Y = {f};\nendmodule\n" for n, (p, f) in GATES.items())
    return sby("count", [HERE / "rtl/gated_reg.sv"], "fv_count", "-DNO_GATE", 2, "", {"rtl.sv": a, "cells.sv": lib, "named.sv": b, "pair.sv": COUNT})


def normal(m: dict, clock: str = "clk", rf: str = "u_core.u_regs.rf.") -> dict:
    """把网表改写成好比较的样子，功能不变。时钟树两边长得完全不一样，咬成环的存储门等价性检查器也不认：
      · 时钟缓冲器去掉，全部接回 clk
      · 门控单元加触发器  →  时钟一直来的触发器，数据前面一个“使能选新值，否则选旧值”的选择器
      · 两个咬住的 a21oi  →  一个锁存器加一个反相器
      · 存储单元一律按实例名起名字，两边才好配对"""
    m = {**m, "ports": {k: v for k, v in m["ports"].items() if k not in ("VPWR", "VGND")}, "cells": dict(m["cells"])}        # 布线以后的网表多出电源和地两个端口
    for i, c in list(m["cells"].items()):                       # 宏（SRAM）拿掉，它的脚变成端口：送给它的每一根线都要比
        if not c["type"].startswith("sky130_fd_sc_"):
            del m["cells"][i]
            for q, b in c["connections"].items():
                if not q.startswith(("vccd", "vssd")):
                    m["ports"][f"{i}__{q}"] = {"direction": "input" if q.startswith("dout") else "output", "bits": list(b)}
    ck = m["ports"][clock]["bits"][0]
    cells = {i: {"type": c["type"], "connections": {q: list(b) for q, b in c["connections"].items()}} for i, c in m["cells"].items()}
    short = lambda c: c["type"].split("__")[-1]
    users: dict = {}
    for i, c in cells.items():
        for q, b in c["connections"].items():
            if b and isinstance(b[0], int):
                users.setdefault(b[0], []).append((i, q))
    alias, gate, idle = {}, {}, []
    todo = [(ck, None)]
    while todo:
        b, en = todo.pop()
        for i, q in users.get(b, []):
            s = short(cells[i])
            if s.startswith("dlclkp") and q == "CLK":
                if en is not None:
                    raise RuntimeError(f"{i}：门控单元后面又接了门控单元，这样改写会丢掉前面那一个使能")
                gate[cells[i]["connections"]["GCLK"][0]] = cells[i]["connections"]["GATE"][0]
                todo.append((cells[i]["connections"]["GCLK"][0], cells[i]["connections"]["GATE"][0]))
            elif q == "A" and not any(cells[i]["connections"].get(o) for o in ("X", "Y")):
                alias[f"没有接 {i}"] = ck                       # 时钟树里只当负载用的单元，输出什么也不接：下面删掉
                idle.append(i)
            elif s.startswith(("clkbuf", "buf")) and q == "A":
                x = cells[i]["connections"]["X"][0]
                (gate.__setitem__(x, en) if en is not None else alias.__setitem__(x, ck))
                todo.append((x, en))
    drop = [i for i, c in cells.items() if short(c).startswith("dlclkp") or c["connections"].get("X", [None])[0] in {**alias, **gate}]
    for i in {*drop, *idle}:
        del cells[i]
    top = max([b for c in m["cells"].values() for v in c["connections"].values() for b in v if isinstance(b, int)] + [b for p in m["ports"].values() for b in p["bits"] if isinstance(b, int)])
    names = {}
    HD = "sky130_fd_sc_hd__"
    for i, c in list(cells.items()):
        k = c["connections"]
        for q, b in k.items():
            if b and b[0] in alias:
                k[q] = [ck]
        if short(c).startswith("dfxtp"):
            if k["CLK"][0] in gate:
                top += 1
                cells[f"{i}__en"] = {"type": HD + "mux2_1", "connections": {"A0": [k["Q"][0]], "A1": list(k["D"]), "S": [gate[k["CLK"][0]]], "X": [top]}}
                k["D"], k["CLK"] = [top], [ck]
            names[f"R_{re.sub('[^A-Za-z0-9]', '_', i)}"] = k["Q"][0]
        elif short(c).startswith("dlxtp"):                     # 工具那一边的寄存器堆用的是工艺库里的锁存器
            names[f"R_{re.sub('[^A-Za-z0-9]', '_', i)}"] = k["Q"][0]
    for i in [i for i in cells if i.startswith(rf + "n_w")]:
        a, b = cells.pop(i)["connections"], cells.pop(rf + "q_" + i[len(rf) + 2:])["connections"]
        if a["B1"] != b["Y"] or b["B1"] != a["Y"] or a["A2"] != b["A2"]:
            raise RuntimeError(f"{i} 这一对没有咬在一起")
        cells[i] = {"type": HD + "dlxtp_1", "connections": {"D": list(a["A1"]), "GATE": list(a["A2"]), "Q": list(b["Y"])}}
        cells[i + "__inv"] = {"type": HD + "inv_1", "connections": {"A": list(b["Y"]), "Y": list(a["Y"])}}
        cells[i + "__pair"] = {"type": HD + "xnor2_1", "connections": {"A": list(a["A1"]), "B": list(b["A1"]), "Y": [top + 1]}}      # 两根数据线必须互补：多看一个输出
        top += 1
        names[f"R_{re.sub('[^A-Za-z0-9]', '_', i)}"] = b["Y"][0]
        m = {**m, "ports": {**m["ports"], f"same_{i[len(rf):]}": {"direction": "output", "bits": [top]}}}
    return {**m, "cells": cells, "netnames": {**{k: {"bits": q["bits"], "hide_name": 0} for k, q in m["ports"].items()}, **{k: {"bits": [b], "hide_name": 0} for k, b in names.items()}}}


def lec(a: Path, b: Path) -> tuple[bool, str]:
    """两份网表是不是同一个电路。"""
    soc = "module soc_top" in Path(b).read_text(encoding="utf-8")
    top, rf = ("soc_top", "u_cpu.u_core.u_regs.rf.") if soc else ("rv32_top", "u_core.u_regs.rf.")
    import cellnet as C
    import netcmp
    B.mkdir(parents=True, exist_ok=True)
    x = []
    for k, f in (("a", a), ("b", b)):
        m = C.read(f, top)
        m["cells"] = {re.sub(r"[\[\]]", "_", i): c for i, c in m["cells"].items() if not re.search(r"__(tap|decap|fill|diode)", c["type"])}
        two = C.faults(m)                                      # 先数来源：一根线上有两个门在推，Yosys 挑其中一个来算，照样说“相等”。真的出过，LVS 也没有看见
        if two:
            return False, f"{f.name} 里 {len(two)} 根线的来源不对：" + "；".join(two[:4])
        v = C.write(normal(m, rf=rf), B / f"lec_{b.parent.name}_{k}.v")
        x.append(netcmp.prepare(ROOT, str(v), B / f"lec_{b.parent.name}_{k}.json", str(C.LIB["tt"]), top, "", None, mapped=True))
    ok, msg = netcmp.compare(ROOT, B / f"lec_{b.parent.name}", *x, timeout=3600)
    return ok, "；".join(msg).replace("RTL ", "布线以前").replace("网表", "布线以后")        # 比较的程序是替综合写的，那里前一份是 RTL；这里两份都是网表


def order(source: Path = HERE / "cells/regfile_order.sv") -> tuple[bool, str]:
    """写成 RTL、只留住次序的寄存器堆，和邻章一个单元一个单元搭的那份是不是同一个电路。译码和最后一级由综合工具自己选，所以要证。"""
    import json
    import cellnet as C
    import netcmp
    import nets
    B.mkdir(parents=True, exist_ok=True)
    js = B / "order.syn.json"
    C._yosys(f"read_liberty -lib -ignore_miss_func {C.LIB['tt']}; read_verilog -sv {source}; synth -flatten -top regfile; abc -liberty {C.LIB['tt']}; opt_clean -purge; write_json {js}")
    q = json.loads(js.read_text(encoding="utf-8"))["modules"]["regfile"]
    m = {"top": "regfile", "attributes": {"top": "1"}, "ports": q["ports"], "netnames": q["netnames"],
         "cells": {re.sub(r"[^\w.]", "_", nets.renamed(i)): {"type": c["type"], "connections": c["connections"]} for i, c in q["cells"].items()}}
    h = nets.part_rf()
    h = {**h, "top": "regfile", "cells": {f"rf.{i}": c for i, c in h["cells"].items()}}
    x = []
    for k, y in (("a", h), ("b", m)):
        two = C.faults(y)
        if two:
            return False, f"{len(two)} 根线的来源不对：" + "；".join(two[:4])
        v = C.write(normal(y, rf="rf."), B / f"order_{k}.v")
        x.append(netcmp.prepare(ROOT, str(v), B / f"order_{k}.json", str(C.LIB["tt"]), "regfile", "", None, mapped=True))
    ok, msg = netcmp.compare(ROOT, B / "order", *x)
    return ok, "；".join(msg)


def layout(name: str, quick: bool = False) -> tuple[bool, str]:
    """布线以后的网表：① 和综合完的那一份等价；② 和原来的 RTL 并排跑。"""
    import json
    import flow as F
    import gate
    d = F.OUT / name
    if not (d / "out.v").is_file():
        return False, f"{name} 还没有布完线，没有网表可以证"
    src = Path(json.loads((d / "case.json").read_text(encoding="utf-8")).get("from", "") or d / "net.v")          # 工具摆的那几份，综合完的网表就是 net.v
    src = src if src.is_file() else F.OUT / src.parent.name / src.name      # 在别的机器上做的：换成这边的同一个位置
    ok, msg = lec(src, d / "out.v") if src.is_file() else (False, "找不到综合完的网表")
    ok2, msg2 = gate.check(d / "out.v", name, quick)
    print(("PASS  " if ok2 else "FAIL  ") + msg2, flush=True)
    return ok and ok2, "等价：" + msg + ("" if ok2 or not ok else "；可是上面的仿真没有通过")


def spoil(m: dict) -> list[tuple[str, dict]]:
    """在一份好的网表里各改一处，等价性检查都应该报错。"""
    import copy
    short = lambda c: c["type"].split("__")[-1]
    out = []

    def one(why: str, change) -> None:
        x = copy.deepcopy(m)
        change(x["cells"])
        out.append((why, x))
    leaf = sorted(i for i, c in m["cells"].items() if short(c).startswith("dlclkp"))
    other = next(i for i in leaf if m["cells"][i]["connections"]["GATE"] != m["cells"][leaf[0]]["connections"]["GATE"])
    ff = next(i for i, c in sorted(m["cells"].items()) if short(c).startswith("dfxtp") and c["connections"]["CLK"] == m["cells"][leaf[0]]["connections"]["GCLK"])
    nand = next(i for i, c in sorted(m["cells"].items()) if short(c).startswith("nand2_"))
    bit = next(i for i in sorted(m["cells"]) if ".rf.n_w7_b3" in i)
    one("一个与非门换成或非门", lambda c: c[nand].__setitem__("type", "sky130_fd_sc_hd__nor2_1"))
    one("一个门控单元接错了使能", lambda c: c[leaf[0]]["connections"].__setitem__("GATE", list(c[other]["connections"]["GATE"])))
    one("一个触发器挂到别人的时钟上", lambda c: c[ff]["connections"].__setitem__("CLK", list(c[other]["connections"]["GCLK"])))
    out_bit = next(p["bits"][0] for k, p in sorted(m["ports"].items()) if p["direction"] == "output" and k.startswith("dmem"))
    one("输出引脚上有两个门在推", lambda c: c[nand]["connections"].__setitem__("Y", [out_bit]))
    one("寄存器堆里一位的两根数据线接成同一根", lambda c: c[bit]["connections"].__setitem__("A1", list(c[bit.replace(".n_w", ".q_w")]["connections"]["A1"])))
    return out


def tail(msg: str) -> str:
    """报错里要紧的那一半：哪里不一样，什么输入看得出来。"""
    m = re.search(r"至少有 \d+ 个地方不相等，(.*)", msg, re.S)
    return m[1] if m else msg


def bugs_lec(net: Path) -> int:
    import cellnet as C
    bad = 0
    top = "soc_top" if "module soc_top" in net.read_text(encoding="utf-8") else "rv32_top"
    for k, (why, m) in enumerate(spoil(C.read(net, top))):
        d = B / f"spoil_{k}"
        d.mkdir(parents=True, exist_ok=True)
        try:
            ok, msg = lec(net, C.write(m, d / "out.v"))
        except (RuntimeError, ValueError) as e:                # 写网表的程序自己就不肯写：一样算拦住了
            ok, msg = False, str(e)
        print(f"{'FAIL' if ok else 'PASS'}  {why}：{'没有报错' if ok else '报错了，' + tail(msg)}", flush=True)
        bad += ok
    return bad


def bugs() -> int:
    bad = 0
    for f in sorted((HERE / "bugs").glob("*.sv")):
        what = re.search(r"^// 检查：(\w+)", f.read_text(encoding="utf-8"), re.M)[1]
        ok, msg = regfile(f) if what == "regfile" else forward(HERE / "rtl2", {"core_trap.sv": f}) if what == "forward" else count(f) if what == "count" else order(f) if what == "order" else (None, "")
        print(f"{'PASS' if ok is False else 'FAIL'}  {f.stem}：{'报错了，' + msg if ok is False else '没有报错'}", flush=True)
        bad += ok is not False
    import same
    for name, what in (("code", "异常的原因编错一种"), ("link", "跳转存的返回地址拿错一拍"), ("x0", "写 x0 没有挡掉"), ("slow", "少拦一种慢的结果")):
        ok, msg = same.core(name)
        found = ok is False and msg.startswith("从复位开始")   # 要一条真的反例；归纳法证不出来不算发现
        print(f"{'PASS' if found else 'FAIL'}  整颗核里{what}：{'报错了，' + msg if found else '没有找到反例：' + msg}", flush=True)
        bad += not found
    ok, msg = same.synth(True)
    print(f"{'PASS' if ok is False else 'FAIL'}  综合完的网表换错一个门：{'报错了，' + tail(msg) if ok is False else '没有报错'}", flush=True)
    return bad + (ok is not False)


def stored(key: str) -> tuple[Path, Path]:
    """data/nets/ 里存着的两份网表，解开：（综合完的，布完线的）。"""
    import gzip
    out = []
    for k in ("from.v", "v"):
        f = B / f"stored_{key}_{k.split('.')[0]}" / "out.v"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(gzip.decompress((HERE / "data/nets" / f"{key}.{k}.gz").read_bytes()))
        out.append(f)
    return out[0], out[1]


def main(a: list[str]) -> int:
    if not a:
        print(__doc__)
        return 0
    if a[0] == "bugs":
        return 1 if bugs() else 0
    if a[0] == "lec":
        ok, msg = lec(Path(a[1]).resolve(), Path(a[2]).resolve())
        print(("PASS  " if ok else "FAIL  ") + msg)
        return 0 if ok else 1
    if a[0] == "spoil":
        return 1 if bugs_lec(stored(a[1])[0]) else 0
    if a[0] in ("stored", "sim"):
        x, y = stored(a[1])
        if a[0] == "sim":
            import gate
            ok, msg = gate.check(y, f"stored_{a[1]}", "all" not in a)
        else:
            ok, msg = lec(x, y)
        print(("PASS  " if ok else "FAIL  ") + msg)
        return 0 if ok else 1
    if a[0] == "same":
        import same
        good = True
        for what, f in (("改过的核和原来的核", same.core), ("综合完的网表和改过的 RTL", same.synth), ("手工的寄存器堆和 cpu/common/regfile.sv", same.array)):
            ok, msg = f()
            print(f"{'PASS' if ok else 'FAIL'}  {what}：{msg}", flush=True)
            good = good and ok
        return 0 if good else 1
    ok, msg = {"forward": forward, "regfile": regfile, "alu": alu, "count": count, "order": order}[a[0]]() if a[0] != "layout" else layout(a[1], "quick" in a)
    print(("PASS  " if ok else "FAIL  ") + msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
