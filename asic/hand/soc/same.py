"""改过的核和原来的核永远一样：没有周期数的限制。还有改过的 RTL 和综合完的网表是同一个电路。

    python3 same.py core            两颗核并排放，收同样的输入，证明引脚上每个周期都一样（归纳法，几秒）
    python3 same.py core 错误名字   先在新的核里放一个错，从复位开始找得出一条真的反例（错误的名字：code link x0 slow）
    python3 same.py synth           综合完的网表（data/nets/hand.from.v.gz）就是 rtl2/ 里写的那个电路；加 bug 先改坏一个门

两颗核的寄存器不一样多，不能一个一个配对。办法是写一份对照表：新核里少掉的那些寄存器，每一刻都能从别的寄存器算出来。
对照表本身也是断言，归纳法一起证：这一拍对得上，下一拍就还对得上。
有三处边界：ALU 从两边都拿掉，换成“同样的操作数，同样的结果”（加法是真的），手工的 ALU 另有证明；门控时钟按“使能”来写；
通用寄存器不复位，假设两边上电时装着同样的垃圾。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "asic/hand/lib"), str(ROOT / "asic/hand/place"), str(ROOT / "tools")]
from env import tool_env  # noqa: E402

B = HERE / "build" / "same"


def rd(p: str) -> str:
    return (ROOT / p).read_text(encoding="utf-8")


def sub1(pat: str, new: str, text: str, flags=re.S) -> str:
    out, n = re.subn(pat, lambda m: new, text, count=1, flags=flags)
    assert n == 1, pat
    return out


def before_end(text: str, module: str, more: str) -> str:
    i = text.index(f"module {module}")
    j = text.index("endmodule", i)
    return text[:j] + more + "\n" + text[j:]


# ── 给两颗核各开一扇窗：里面的寄存器接到端口上，好写断言 ──
def regfile(text, name, ff_only):
    if ff_only:
        text = re.sub(r"`else.*?`endif\nendmodule.*", "endmodule\n", text.replace("`ifdef NO_GATE", ""), flags=re.S)
    text = text.replace("module regfile #", f"module {name} #").replace("    output logic [31:0] rdata2\n);", "    output logic [31:0] rdata2,\n    output logic [1023:0] st\n);")
    return before_end(text, name, "    for (genvar gi = 0; gi < 32; gi++) begin : g_st assign st[32 * gi +: 32] = regs[gi]; end")


CSRW = 2 + 3 + 32 * 5 + 128
A_CSR = "{st_mie, st_mpie, meie, mtie, msie, mtvec, mscratch, mepc, mcause, mtval, mcycle, minstret}"


def csr(text, name):
    text = text.replace("module csr #", f"module {name} #")
    text = sub1(r"input  logic \[63:0\] mtime\n\);", f"input  logic [63:0] mtime,\n    output logic [{CSRW - 1}:0] st\n);", text)
    return before_end(text, name, f"    assign st = {A_CSR};")


def dress(text, name, rf, cs, ports, assigns, alu, y):
    text = text.replace("module core_trap #", f"module {name} #")
    text = sub1(r"output rv_pkg::retire_t ret\n\);", "output rv_pkg::retire_t ret,\n    input logic [31:0] y_in,\n    output logic [31:0] x_a, x_b,\n    output logic [3:0] x_op,\n    output logic [1023:0] x_regs,\n    output logic [%d:0] x_csr,\n%s\n);" % (CSRW - 1, ports), text)
    text = sub1(r"\n    regfile #", f"\n    {rf} #", text)
    text = sub1(r"\.rdata2 \((\w+)\)\n    \);", re.search(r"\.rdata2 \((\w+)\)\n    \);", text)[0].replace("\n    );", ", .st (x_regs)\n    );"), text)
    text = sub1(r"\n    csr u_csr \(", f"\n    {cs} u_csr (.st (x_csr), ", text)
    text = sub1(r"\n    alu u_alu \(.*?\);", f"\n    assign {y} = y_in;", text)
    return before_end(text, name, f"    assign x_a = alu_a;\n    assign x_b = alu_b;\n    assign x_op = {alu};\n{assigns}")


def window(prefix, items):
    """items：（名字，位宽，在核里怎样写）"""
    return ",\n".join(f"    output logic [{w - 1}:0] {prefix}_{n}" for n, w, _ in items), "\n".join(f"    assign {prefix}_{n} = {e};" for n, _, e in items)


A = [("pc", 32, "pc"), ("stopped", 1, "stopped"),
     ("if_v", 1, "if_id.valid"), ("if_pc", 32, "if_id.pc"), ("if_in", 32, "if_id.insn"),
     ("ex_v", 1, "id_ex.valid"), ("ex_pc", 32, "id_ex.pc"), ("ex_in", 32, "id_ex.insn"), ("ex_ctrl", 21, "id_ex.ctrl"), ("ex_imm", 32, "id_ex.imm"), ("ex_rd", 5, "id_ex.rd"), ("ex_rs1", 5, "id_ex.rs1"), ("ex_rs2", 5, "id_ex.rs2"),
     ("ex_f3", 3, "id_ex.funct3"), ("ex_d1", 32, "id_ex.rs1_data"), ("ex_d2", 32, "id_ex.rs2_data"), ("ex_csr", 1, "id_ex.sys.csr"), ("ex_wen", 1, "id_ex.sys.csr_wen"), ("ex_mret", 1, "id_ex.sys.mret"), ("ex_exc", 1, "id_ex.sys.exc"), ("ex_cause", 4, "id_ex.sys.cause"),
     ("mm_v", 1, "ex_mem.valid"), ("mm_we", 1, "ex_mem.ctrl.reg_we"), ("mm_re", 1, "ex_mem.ctrl.mem_re"), ("mm_st", 1, "ex_mem.ctrl.mem_we"), ("mm_wbsel", 2, "ex_mem.ctrl.wb_sel"), ("mm_halt", 1, "ex_mem.ctrl.halt"), ("mm_ill", 1, "ex_mem.ctrl.illegal"), ("mm_rd", 5, "ex_mem.rd"), ("mm_f3", 3, "ex_mem.funct3"),
     ("mm_res", 32, "ex_mem.result"), ("mm_sd", 32, "ex_mem.store_data"), ("mm_pc", 32, "ex_mem.pc"), ("mm_ca", 12, "ex_mem.csr_addr"), ("mm_tval", 32, "ex_mem.tval"), ("mm_csr", 1, "ex_mem.sys.csr"), ("mm_wen", 1, "ex_mem.sys.csr_wen"), ("mm_mret", 1, "ex_mem.sys.mret"), ("mm_exc", 1, "ex_mem.sys.exc"), ("mm_cause", 4, "ex_mem.sys.cause"),
     ("wb_v", 1, "mem_wb.valid"), ("wb_we", 1, "mem_wb.ctrl.reg_we"), ("wb_halt", 1, "mem_wb.ctrl.halt"), ("wb_ill", 1, "mem_wb.ctrl.illegal"), ("wb_rd", 5, "mem_wb.rd"), ("wb_d", 32, "mem_wb.wb_data")]
Bw = [("pc", 30, "pc"), ("stopped", 1, "stopped"), ("if_v", 1, "ifid_v"), ("if_in", 32, "insn"),
      ("ex_v", 1, "idex_v"), ("ex_pc", 30, "ex_pc"), ("ex_in", 32, "ex_insn"), ("ex_we", 1, "ex.reg_we"), ("ex_halt", 1, "ex.halt"), ("ex_mret", 1, "ex.mret"), ("ex_exc", 1, "ex.exc"), ("ex_code", 2, "ex.code"), ("f1", 3, "{f1_mem, f1_wb, f1_reg}"), ("f2", 3, "{f2_mem, f2_wb, f2_reg}"),
      ("mm_v", 1, "exmem_v"), ("mm_we", 1, "mm.reg_we"), ("mm_re", 1, "mm.mem_re"), ("mm_st", 1, "mm.mem_we"), ("mm_halt", 1, "mm.halt"), ("mm_csr", 1, "mm.csr"), ("mm_mret", 1, "mm.mret"), ("mm_exc", 1, "mm.exc"), ("mm_code", 2, "mm.code"), ("mm_f3", 3, "mm.funct3"), ("mm_rd", 5, "mm.rd"),
      ("mm_res", 32, "mm_result"), ("mm_sd", 32, "mm_store"), ("mm_pc", 30, "mm_pc"), ("wb_v", 1, "memwb_v"), ("wb_we", 1, "wb_we"), ("wb_halt", 1, "wb_halt"), ("wb_rd", 5, "memwb_rd"), ("wb_d", 32, "wb_data")]

BUGS = {"": lambda t: t,
        "code": lambda t: t.replace("id.code   = {!is_ecall, is_ecall || !dec.illegal};", "id.code   = {!is_ecall, !dec.illegal};"),
        "link": lambda t: t.replace("r_link ? {ifid_pc, 2'b00} : alu_y", "r_link ? {pc, 2'b00} : alu_y"),
        "x0": lambda t: t.replace("(is_csr || (plain && dec.reg_we)) && id_rd != 5'd0", "(is_csr || (plain && dec.reg_we))"),
        "slow": lambda t: t.replace("assign ex_slow = ex_insn[6] == ex_insn[4];", "assign ex_slow = !ex_insn[6] && !ex_insn[4];")}

TOP = """
module both (input logic clk, input logic rst, input logic [31:0] imem_rdata, dmem_rdata, input logic irq_software, irq_timer, irq_external, input logic [63:0] mtime);
    logic [31:0] ia, da, dw, ib, db, dwb; logic ra, rb, ha, hb, ila, ilb; logic [3:0] wa, wb;
    rv_pkg::retire_t reta, retb;
    logic [31:0] aa, ab, ba, bb; logic [3:0] ao, bo;
    (* anyseq *) logic [31:0] any1, any2;
    logic [31:0] ya, yb;
    assign ya = ao == 4'd0 ? aa + ab : any1;                            // 加法是真的，别的运算只知道：同样的操作数，同样的结果
    assign yb = (aa == ba && ab == bb && ao == bo) ? ya : bo == 4'd0 ? ba + bb : any2;
    logic [1023:0] rega, regb; logic [%(csr)d:0] ca, cb;
%(decl)s
    core_a u_a (.clk, .rst, .imem_addr (ia), .imem_rdata, .dmem_addr (da), .dmem_re (ra), .dmem_wdata (dw), .dmem_wstrb (wa), .dmem_rdata, .irq_software, .irq_timer, .irq_external, .mtime,
        .halt (ha), .illegal (ila), .ret (reta), .y_in (ya), .x_a (aa), .x_b (ab), .x_op (ao), .x_regs (rega), .x_csr (ca)%(cona)s);
    core_b u_b (.clk, .rst, .imem_addr (ib), .imem_rdata, .dmem_addr (db), .dmem_re (rb), .dmem_wdata (dwb), .dmem_wstrb (wb), .dmem_rdata, .irq_software, .irq_timer, .irq_external, .mtime,
        .halt (hb), .illegal (ilb), .ret (retb), .y_in (yb), .x_a (ba), .x_b (bb), .x_op (bo), .x_regs (regb), .x_csr (cb)%(conb)s);

    // EX 段里的这条指令，原来的译码器怎样说
    rv_pkg::ctrl_t d0, d; logic [31:0] di; logic [31:0] in; logic s_csr, s_wen, s_mret, s_exc; logic [3:0] s_cause;
    assign in = a_ex_in;
    decoder u_d (.insn (in), .ctrl (d0), .imm (di));
    always_comb begin
        d = d0; s_csr = 0; s_wen = 0; s_mret = 0; s_exc = 0; s_cause = 0;
        if (in[6:0] == 7'b1110011 && in[13:12] != 0) begin d = '0; d.reg_we = 1; d.uses_rs1 = !in[14]; s_csr = 1; s_wen = in[13:12] == 1 || in[19:15] != 0; end
        else if (in == 32'h30200073) begin d = '0; s_mret = 1; end
        else if (in == 32'h10500073) d = '0;
        else if (in == 32'h73 || d0.illegal) begin d = '0; s_exc = 1; s_cause = in == 32'h73 ? 4'd11 : 4'd2; end
    end
    function automatic logic [1:0] codeof(input logic [3:0] c); codeof = c == 4'd11 ? 2'd1 : c[1:0]; endfunction

    logic started = 1'b0, second = 1'b0;
    always_ff @(posedge clk) begin started <= 1'b1; second <= started; end
    always @(posedge clk) if (!started) assume (!second);
    logic [31:0] bm; assign bm = {{8{wa[3]}}, {8{wa[2]}}, {8{wa[1]}}, {8{wa[0]}}};
    logic [31:0] r1, r2;
    assign r1 = in[19:15] == 0 ? 32'd0 : rega[32 * in[19:15] +: 32];
    assign r2 = in[24:20] == 0 ? 32'd0 : rega[32 * in[24:20] +: 32];
    logic h1m, h1w, h2m, h2w;
    assign h1m = a_mm_v && a_mm_we && a_mm_rd != 0 && a_mm_rd == in[19:15];
    assign h1w = a_wb_v && a_wb_we && a_wb_rd != 0 && a_wb_rd == in[19:15];
    assign h2m = a_mm_v && a_mm_we && a_mm_rd != 0 && a_mm_rd == in[24:20];
    assign h2w = a_wb_v && a_wb_we && a_wb_rd != 0 && a_wb_rd == in[24:20];
    always @(posedge clk) if (!started) begin
        assume (rst);
    end else begin
        if (!second) assume (rega[1023:32] == regb[1023:32]);          // 通用寄存器不复位：第一拍以后两边装着同样的垃圾
        // ── 引脚 ──
        o_fetch: assert (ia[31:2] == ib[31:2]);
        o_ctl:   assert (ra == rb && wa == wb && ha == hb && ila == ilb);
        o_addr:  assert (!(ra || wa != 0) || da == db);
        o_data:  assert (((dw ^ dwb) & bm) == 0);
        // ── 对照表 ──
        i_pc:    assert (a_pc[31:2] == b_pc && !a_pc[0] && (!a_pc[1] || (a_mm_v && a_mm_exc)));
        i_stop:  assert (a_stopped == b_stopped && !(a_stopped && (a_if_v || a_ex_v)));
        i_if:    assert (a_if_v == b_if_v && (!a_if_v || (a_if_in == b_if_in && a_if_pc == {b_pc - 30'd1, 2'b00})));
        i_exv:   assert (a_ex_v == b_ex_v);
        if (a_ex_v) begin
            i_ex1: assert (a_ex_in == b_ex_in && a_ex_pc == {b_ex_pc, 2'b00} && b_pc == b_ex_pc + 30'd2);
            i_ex6: assert (a_ex_d1 == r1 && a_ex_d2 == r2);
            i_ex2: assert (a_ex_ctrl == d && a_ex_imm == di && a_ex_f3 == in[14:12] && a_ex_rd == in[11:7]
                           && a_ex_rs1 == in[19:15] && a_ex_rs2 == in[24:20]);
            i_ex3: assert (a_ex_csr == s_csr && a_ex_wen == s_wen && a_ex_mret == s_mret && a_ex_exc == s_exc
                           && a_ex_cause == s_cause);
            i_ex4: assert (b_ex_we == (d.reg_we && in[11:7] != 0) && b_ex_halt == d.halt && b_ex_mret == s_mret && b_ex_exc == s_exc && (!s_exc || b_ex_code == codeof(s_cause)));
            i_ex5: assert (b_f1 == {h1m, h1w && !h1m, !h1m && !h1w} && b_f2 == {h2m, h2w && !h2m, !h2m && !h2w});
        end
        i_mmv:   assert (a_mm_v == b_mm_v);
        if (a_mm_v) begin
            i_mm1: assert (a_mm_pc == {b_mm_pc, 2'b00} && a_mm_rd == b_mm_rd && a_mm_f3 == b_mm_f3 && !a_mm_ill);
            i_mm2: assert (b_mm_we == (a_mm_we && a_mm_rd != 0) && a_mm_re == b_mm_re && a_mm_st == b_mm_st && a_mm_halt == b_mm_halt && a_mm_csr == b_mm_csr && a_mm_mret == b_mm_mret && a_mm_exc == b_mm_exc);
            i_mm3: assert (!(a_mm_re || a_mm_st) || !(a_mm_exc || a_mm_csr || a_mm_mret || a_mm_halt));
            i_mm4: assert ((a_mm_wbsel == rv_pkg::WB_MEM) == a_mm_re && !(a_mm_re && a_mm_st) && !(a_mm_csr && (a_mm_exc || a_mm_mret || a_mm_halt)) && !(a_mm_mret && (a_mm_exc || a_mm_halt)));
            i_mm5: assert (a_mm_exc || !(a_mm_we || a_mm_re || a_mm_st || a_mm_csr) || a_mm_res == b_mm_res);
            i_mm6: assert (!a_mm_st || a_mm_sd == b_mm_sd);
            i_mm7: assert (!a_mm_csr || (a_mm_ca == b_mm_sd[31:20] && a_mm_wen == (a_mm_f3[1:0] == 1 || b_mm_sd[19:15] != 0) && a_mm_tval == b_mm_sd));
            i_mm8: assert (!a_mm_exc || (b_mm_code == codeof(a_mm_cause) && (a_mm_cause == 0 || a_mm_cause == 11 || a_mm_cause == 2 || a_mm_cause == 3)));
            i_mm9: assert (!a_mm_exc || a_mm_tval == (a_mm_cause == 0 ? {b_mm_res[31:1], 1'b0} : a_mm_cause == 2 ? b_mm_sd : 32'd0));
        end
        i_wb:    assert (a_wb_v == b_wb_v && !(a_wb_v && a_wb_ill));
        if (a_wb_v) begin
            i_wb1: assert (b_wb_we == (a_wb_we && a_wb_rd != 0) && a_wb_halt == b_wb_halt);
            i_wb2: assert (!b_wb_we || (a_wb_rd == b_wb_rd && a_wb_d == b_wb_d));
        end
        i_regs:  assert (rega[1023:32] == regb[1023:32]);
        i_csr1:  assert (ca[%(csr)d:128] == cb[%(csr)d:128] && ca[%(tv)d] == 1'b0 && ca[%(ep1)d:%(ep0)d] == 2'b00);
        i_csr2:  assert (ca[127:64] == cb[127:64]);
        i_csr3:  assert (ca[63:0] == cb[63:0]);
    end
    always @(posedge clk) if (started && !rst) begin
        c_trap: cover (a_mm_v && a_mm_exc);
        c_two:  cover (a_ex_v && a_mm_v && a_wb_v && h1m && h2w && !h2m);
    end
endmodule
"""


def core(bug: str = "") -> tuple[bool, str]:
    """没有错：归纳法证。放了错：从复位开始找反例，找得到才算数（归纳法证不出来，也可能只是对照表写得不够）。"""
    mode, depth = ("bmc", 9) if bug else ("prove", 3)          # 连着 3 个周期都对得上，下一个就对得上；只看 1 个不够，有些对不上的状态根本走不到，它不知道
    d = B / f"core_{bug or 'none'}"
    d.mkdir(parents=True, exist_ok=True)
    pa, xa = window("a", A)
    pb, xb = window("b", Bw)
    newcore = rd("asic/hand/soc/rtl2/core_trap.sv")
    broken = BUGS[bug](newcore)
    assert bool(bug) == (broken != newcore)
    broken = re.sub(r"`ifdef FORMAL.*?`endif", "", broken, count=1, flags=re.S)
    files = {
        "alu_pkg.sv": rd("cpu/common/alu_pkg.sv"), "rv_pkg.sv": rd("cpu/common/rv_pkg.sv"), "decoder.sv": rd("cpu/common/decoder.sv"), "lsu.sv": rd("cpu/common/lsu.sv"),
        "gated.sv": rd("asic/hand/soc/rtl/gated_reg.sv"), "count.sv": rd("asic/hand/soc/rtl2/count_seg.sv"),
        "rfa.sv": regfile(rd("cpu/common/regfile.sv"), "regfile_a", False), "rfb.sv": regfile(rd("asic/hand/soc/rtl/regfile.sv"), "regfile_b", True),
        "csra.sv": csr(rd("cpu/trap/csr.sv"), "csr_a"), "csrb.sv": csr(rd("asic/hand/soc/rtl2/csr.sv"), "csr_b"),
        "corea.sv": dress(rd("cpu/trap/core_trap.sv"), "core_a", "regfile_a", "csr_a", pa, xa, "id_ex.ctrl.alu_op", "alu_y"),
        "coreb.sv": dress(broken, "core_b", "regfile_b", "csr_b", pb, xb, "alu_op", "alu_y")}
    decl = "\n".join(f"    logic [{w - 1}:0] {p}_{n};" for p, xs in (("a", A), ("b", Bw)) for n, w, _ in xs)
    con = lambda p, xs: "".join(f", .{p}_{n}" for n, _, _ in xs)
    epc, tvec = 192, 256                                       # CSR 那扇窗里 mepc、mtvec 从第几位开始
    files["top.sv"] = TOP % {"csr": CSRW - 1, "decl": decl, "cona": con("a", A), "conb": con("b", Bw), "tv": tvec + 1, "ep1": epc + 1, "ep0": epc}
    for n, t in files.items():
        (d / n).write_text(t, encoding="utf-8")
    (d / "p.sby").write_text("\n".join(["[options]", f"mode {mode}", f"depth {depth}", "timeout 290", "[engines]", "smtbmc bitwuzla", "[script]", *(f"read_verilog -formal -sv -DNO_GATE {n}" for n in files), "prep -top both", "memory_map", "opt -fast", "[files]", *files]) + "\n", encoding="utf-8")
    r = subprocess.run(["sby", "-f", "p.sby"], cwd=d, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if "DONE (PASS" in r.stdout:
        return True, "归纳法成立：不管跑多久、输入是什么，两颗核的引脚每个周期都一样"
    m = re.search(r"[Aa]ssert failed in both: (\S+)", r.stdout)
    if not m:
        return False, "没有跑完：" + r.stdout.strip()[-300:]
    if "returned pass for basecase" in r.stdout:
        return False, f"归纳法没有证出来，对照表里的 {m[1]} 推不下去；这不等于有反例"
    k = re.findall(r"Checking assertions in step (\d+)\.\.", r.stdout)
    return False, f"从复位开始第 {k[-1]} 个周期，{m[1]} 就对不上了"


def synth(bug: bool = False) -> tuple[bool, str]:
    """rtl2/ 里写的核，综合、接上手工的部件以后，还是不是它。寄存器堆两边都拿掉，它的脚当成引脚来比；ALU 用课程原来的 RTL；寄存器堆那一块另证。"""
    import cellnet as C
    import cpu
    import netcmp
    import nets
    import verify as V
    w = B / f"synth{'_bug' if bug else ''}"
    w.mkdir(parents=True, exist_ok=True)
    rf = "u_core.u_regs.rf."
    m = C.read(V.stored("hand")[0], "rv32_top")
    m["cells"] = {re.sub(r"[\[\]]", "_", i): c for i, c in m["cells"].items()}
    if bug:
        i = next(i for i, c in sorted(m["cells"].items()) if "nand2_" in c["type"] and ".rf." not in i)
        m["cells"][i]["type"] = "sky130_fd_sc_hd__nor2_1"
    names = {k.replace("\\", ""): v for k, v in m["netnames"].items()}
    m["cells"] = {i: c for i, c in m["cells"].items() if not i.startswith(rf)}
    for k in ("we", "waddr", "wdata", "raddr1", "raddr2", "rdata1", "rdata2"):
        m["ports"][f"rf_{k}"] = {"direction": "input" if k.startswith("rdata") else "output", "bits": list(names[rf + k]["bits"])}
    n = V.normal(m, rf="没有.")
    ff = {c["connections"]["Q"][0] for c in n["cells"].values() if "dfxtp" in c["type"]}
    n["netnames"] = {**{k: {"bits": p["bits"], "hide_name": 0} for k, p in n["ports"].items()},
                     **{k: {"bits": v["bits"], "hide_name": 0} for k, v in names.items() if not v.get("hide_name") and k not in n["ports"] and any(b in ff for b in v["bits"])}}
    gate = netcmp.prepare(ROOT, str(C.write(n, w / "gate.v")), w / "gate.json", str(C.LIB["tt"]), "rv32_top", "", None, mapped=True)
    ports = "    output logic rf_we,\n    output logic [4:0] rf_waddr, rf_raddr1, rf_raddr2,\n    output logic [31:0] rf_wdata,\n    input logic [31:0] rf_rdata1, rf_rdata2\n);"
    files = []
    for f in cpu.files(HERE / "rtl2", gate=False):
        if f.name == "regfile.sv":
            continue
        s = rd("cpu/common/alu.sv") if f.name == "alu.sv" else f.read_text(encoding="utf-8")
        if f.name == "core_trap.sv":
            s = sub1(r"output rv_pkg::retire_t ret\n\);", "output rv_pkg::retire_t ret,\n" + ports, s)
            s = sub1(r"    regfile #\(.*?\n    \);", "    assign rf_we = memwb_v && wb_we;\n    assign rf_waddr = memwb_rd;\n    assign rf_wdata = wb_data;\n    assign rf_raddr1 = ex_insn[19:15];\n    assign rf_raddr2 = ex_insn[24:20];\n    assign rf1 = rf_rdata1;\n    assign rf2 = rf_rdata2;", s)
        (w / f.name).write_text(s, encoding="utf-8")
        files.append(str(w / f.name))
    s = sub1(r"output logic        halt\n\);", "output logic        halt,\n" + ports, rd(nets.TOP))
    s = sub1(r"\.halt,\n", ".halt, .rf_we, .rf_waddr, .rf_wdata, .rf_raddr1, .rf_raddr2, .rf_rdata1, .rf_rdata2,\n", s)
    (w / "rv32_top.sv").write_text(s, encoding="utf-8")
    gold = netcmp.prepare(ROOT, " ".join([*files, str(w / "rv32_top.sv")]), w / "gold.json", None, "rv32_top", "-DNO_GATE")
    ok, msg = netcmp.compare(ROOT, w / "lec", gold, gate, timeout=600)
    return ok, "；".join(msg)


def array() -> tuple[bool, str]:
    """手工的寄存器堆，这一章用的是没有那 32 个延迟单元的写法：和 cpu/common/regfile.sv 每个周期都一样，归纳法。"""
    import nets
    import rf_check
    rf_check.B = B
    r = rf_check.formal(nets.part_rf(), "low")
    return (r[0], str(r[1])) if isinstance(r, tuple) else (bool(r), "")


def main(a: list[str]) -> int:
    if a[:1] == ["core"]:
        ok, msg = core(a[1] if len(a) > 1 else "")
    elif a[:1] == ["synth"]:
        ok, msg = synth("bug" in a)
    elif a[:1] == ["array"]:
        ok, msg = array()
    else:
        print(__doc__)
        return 0 if not a else 2
    print(("PASS  " if ok else "FAIL  ") + msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
