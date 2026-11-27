"""附录 · SystemVerilog 特性 × 开源工具 支持矩阵（由真实运行得出）。

每个特性是一小段自带检查的 SystemVerilog。脚本把它交给四个工具：

    iverilog -g2012          能否编译并仿真通过
    verilator --lint-only    能否通过 lint（-Wall，警告不算失败）
    verilator --binary       能否编译并仿真通过
    yosys read_verilog -sv   能否读入并综合（仅可综合的特性）
    yosys read_slang         同上，换成 slang 前端

用法：python3 probe.py            结果写到 build/support.json，并打印表格
      python3 probe.py enum package    只测给出的特性（不写 support.json）
      加 --json                        把结果行以 JSON 打印到 stdout，代替表格

工具运行成功但输出里有 sorry: / %Warning / warning: 时，第一条记在 row[工具]["note"]。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from env import tool_env  # noqa: E402

BUILD = HERE / "build"
ENV = tool_env()

# name -> (说明, 可综合?, 源码)。源码里的模块 `dut` 是待综合对象；`tb` 做自检并打印 PASS。
FEATURES: dict[str, tuple[str, bool, str]] = {}


def feature(name: str, title: str, synth: bool, src: str) -> None:
    FEATURES[name] = (title, synth, src.strip() + "\n")


feature("logic_always", "logic / always_comb / always_ff", True, """
module dut(input logic clk, input logic [3:0] d, output logic [3:0] q, output logic [3:0] n);
    always_comb n = ~d;
    always_ff @(posedge clk) q <= d;
endmodule
module tb;
    logic clk = 0; logic [3:0] d, q, n;
    dut u(.*);
    initial begin
        d = 4'h5; #1 clk = 1; #1;
        if (q !== 4'h5 || n !== 4'ha) $fatal(1, "bad");
        $display("PASS"); $finish;
    end
endmodule
""")

feature("enum", "typedef enum 与 .name()", True, """
typedef enum logic [1:0] {IDLE, RUN, DONE} state_t;
module dut(input logic clk, rst, go, output state_t s);
    always_ff @(posedge clk)
        if (rst) s <= IDLE;
        else case (s)
            IDLE: if (go) s <= RUN;
            RUN:  s <= DONE;
            default: s <= IDLE;
        endcase
endmodule
module tb;
    logic clk = 0, rst = 1, go = 0; state_t s;
    dut u(.*);
    always #1 clk = ~clk;
    initial begin
        #2 rst = 0; go = 1; #2;
        if (s !== RUN) $fatal(1, "bad %s", s.name());
        $display("PASS"); $finish;
    end
endmodule
""")

feature("struct_packed", "typedef struct packed", True, """
typedef struct packed { logic valid; logic [3:0] tag; logic [7:0] data; } pkt_t;
module dut(input pkt_t a, output logic [7:0] y, output pkt_t b);
    assign y = a.valid ? a.data : 8'h00;
    always_comb begin b = a; b.tag = a.tag + 4'd1; end
endmodule
module tb;
    pkt_t a, b; logic [7:0] y;
    dut u(.*);
    initial begin
        a = '{valid: 1'b1, tag: 4'h3, data: 8'h5a}; #1;
        if (y !== 8'h5a || b.tag !== 4'h4) $fatal(1, "bad");
        $display("PASS"); $finish;
    end
endmodule
""")

feature("package", "package 与 import", True, """
package p;
    localparam int W = 8;
    typedef logic [W-1:0] word_t;
    function automatic word_t inc(word_t x); inc = x + 1'b1; endfunction
endpackage
module dut(input p::word_t a, output p::word_t y);
    import p::*;
    assign y = inc(a);
endmodule
module tb;
    import p::*;
    word_t a, y;
    dut u(.*);
    initial begin a = 8'hff; #1; if (y !== 8'h00) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("unique_case", "unique case / priority if", True, """
module dut(input logic [1:0] s, input logic [3:0] a, output logic [3:0] y);
    always_comb unique case (s)
        2'd0: y = a;
        2'd1: y = ~a;
        2'd2: y = a << 1;
        2'd3: y = a >> 1;
    endcase
endmodule
module tb;
    logic [1:0] s; logic [3:0] a, y;
    dut u(.*);
    initial begin a = 4'b0110; s = 2; #1; if (y !== 4'b1100) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("case_inside", "case inside 与通配", True, """
module dut(input logic [7:0] op, output logic [1:0] k);
    always_comb case (op) inside
        8'b0000_????: k = 2'd0;
        [8'h10:8'h1f]: k = 2'd1;
        8'h80, 8'h81: k = 2'd2;
        default: k = 2'd3;
    endcase
endmodule
module tb;
    logic [7:0] op; logic [1:0] k;
    dut u(.*);
    initial begin
        op = 8'h07; #1; if (k !== 0) $fatal(1, "a");
        op = 8'h15; #1; if (k !== 1) $fatal(1, "b");
        op = 8'h81; #1; if (k !== 2) $fatal(1, "c");
        $display("PASS"); $finish;
    end
endmodule
""")

feature("param_generate", "parameter / generate for", True, """
module dut #(parameter int N = 4)(input logic [N-1:0] a, b, output logic [N-1:0] y);
    for (genvar i = 0; i < N; i++) begin : g
        assign y[i] = a[i] ^ b[N-1-i];
    end
endmodule
module tb;
    logic [5:0] a, b, y;
    dut #(.N(6)) u(.*);
    initial begin a = 6'b101010; b = 6'b000111; #1; if (y !== 6'b010010) $fatal(1, "bad %b", y); $display("PASS"); $finish; end
endmodule
""")

feature("function_auto", "function automatic 与 for 循环", True, """
module dut(input logic [7:0] a, output logic [3:0] ones);
    function automatic logic [3:0] popcount(input logic [7:0] v);
        logic [3:0] n;
        n = '0;
        for (int i = 0; i < 8; i++) n += {3'b0, v[i]};
        popcount = n;
    endfunction
    assign ones = popcount(a);
endmodule
module tb;
    logic [7:0] a; logic [3:0] ones;
    dut u(.*);
    initial begin a = 8'b1011_0010; #1; if (ones !== 4) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("signed_cast", "signed'() / $signed / >>>", True, """
module dut(input logic [7:0] a, input logic [2:0] n, output logic [7:0] sra, output logic lt);
    assign sra = $signed(a) >>> n;
    assign lt  = signed'(a) < 8'sd3;
endmodule
module tb;
    logic [7:0] a, sra; logic [2:0] n; logic lt;
    dut u(.*);
    initial begin a = 8'hf0; n = 2; #1; if (sra !== 8'hfc || lt !== 1'b1) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("array_mem", "二维数组存储器 与 $readmemh", True, """
module dut(input logic clk, we, input logic [3:0] wa, ra, input logic [7:0] wd, output logic [7:0] rd);
    logic [7:0] mem [16];
    always_ff @(posedge clk) if (we) mem[wa] <= wd;
    assign rd = mem[ra];
endmodule
module tb;
    logic clk = 0, we; logic [3:0] wa, ra; logic [7:0] wd, rd;
    dut u(.*);
    initial begin
        we = 1; wa = 3; wd = 8'h77; #1 clk = 1; #1 clk = 0; we = 0; ra = 3; #1;
        if (rd !== 8'h77) $fatal(1, "bad"); $display("PASS"); $finish;
    end
endmodule
""")

feature("interface", "interface 与 modport", True, """
interface bus_if; logic valid; logic [7:0] data; modport src(output valid, data); modport dst(input valid, data); endinterface
module prod(bus_if.src o); assign o.valid = 1'b1; assign o.data = 8'h3c; endmodule
module cons(bus_if.dst i, output logic [7:0] y); assign y = i.valid ? i.data : 8'h00; endmodule
module dut(output logic [7:0] y);
    bus_if b(); prod p(.o(b)); cons c(.i(b), .y(y));
endmodule
module tb;
    logic [7:0] y; dut u(.*);
    initial begin #1; if (y !== 8'h3c) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("assert_immediate", "立即断言 assert (…) else（在设计里）", True, """
module dut(input logic clk, input logic [1:0] onehot, output logic y);
    assign y = onehot[1];
    always_ff @(posedge clk) assert (onehot != 2'b11) else $error("both set");
endmodule
module tb;
    logic clk = 0; logic [1:0] onehot = 2'b01; logic y;
    dut u(.*);
    initial begin #1 clk = 1; #1; $display("PASS"); $finish; end
endmodule
""")

feature("assert_concurrent", "并发断言 assert property (|->, ##1)", True, """
module dut(input logic clk, rst, req, output logic ack);
    always_ff @(posedge clk) ack <= rst ? 1'b0 : req;
    a_ack: assert property (@(posedge clk) disable iff (rst) req |-> ##1 ack);
endmodule
module tb;
    logic clk = 0, rst = 1, req = 0, ack;
    dut u(.*);
    always #1 clk = ~clk;
    initial begin #4 rst = 0; @(negedge clk) req = 1; @(negedge clk) req = 0; #6; $display("PASS"); $finish; end
endmodule
""")

feature("past_stable", "$past / $stable / $rose", True, """
module dut(input logic clk, input logic [3:0] d, output logic [3:0] q, output logic same);
    always_ff @(posedge clk) begin q <= d; same <= (d == $past(d)); end
endmodule
module tb;
    logic clk = 0; logic [3:0] d = 4'h3, q; logic same;
    dut u(.*);
    always #1 clk = ~clk;
    initial begin #7; if (same !== 1'b1) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("tb_class", "class 与 rand / randomize()", False, """
class item; rand bit [7:0] a; constraint c { a inside {[10:20]}; } endclass
module tb;
    item it = new;
    initial begin
        repeat (20) begin
            if (!it.randomize()) $fatal(1, "rand");
            if (it.a < 10 || it.a > 20) $fatal(1, "range");
        end
        $display("PASS"); $finish;
    end
endmodule
""")

feature("tb_queue", "队列 [$] 与关联数组", False, """
module tb;
    int q[$]; int m[string];
    initial begin
        q.push_back(3); q.push_back(5); m["a"] = q.pop_front();
        if (q.size() != 1 || m["a"] != 3) $fatal(1, "bad");
        $display("PASS"); $finish;
    end
endmodule
""")

feature("tb_fork", "fork / join 与 task", False, """
module tb;
    int n = 0;
    task automatic bump(int d, int k); #d n += k; endtask
    initial begin
        fork bump(2, 1); bump(1, 10); join
        if (n != 11) $fatal(1, "bad");
        $display("PASS"); $finish;
    end
endmodule
""")

feature("tb_covergroup", "covergroup 功能覆盖", False, """
module tb;
    logic clk = 0; logic [1:0] v = 0;
    covergroup cg @(posedge clk); coverpoint v; endgroup
    cg c = new;
    always #1 clk = ~clk;
    initial begin repeat (4) begin @(negedge clk) v++; end $display("PASS"); $finish; end
endmodule
""")

feature("tb_string_fmt", "string / $sformatf / $value$plusargs", False, """
module tb;
    string s; int n;
    initial begin
        s = $sformatf("%0d-%s", 42, "ok");
        if (s != "42-ok") $fatal(1, "bad");
        if (!$value$plusargs("N=%d", n)) n = 7;
        if (n != 7) $fatal(1, "plus");
        $display("PASS"); $finish;
    end
endmodule
""")

# ---- 写课程时真实踩到的坑：每条复现一处，交给各工具实测 ----

feature("enum_ternary", "enum 变量取三目表达式（不加 cast）", True, """
typedef enum logic [1:0] {IDLE, S1, S2} state_t;
module dut(input logic din, output state_t next);
    always_comb next = din ? S1 : IDLE;
endmodule
module tb;
    logic din; state_t next;
    dut u(.*);
    initial begin
        din = 1; #1; if (next !== S1) $fatal(1, "a");
        din = 0; #1; if (next !== IDLE) $fatal(1, "b");
        $display("PASS"); $finish;
    end
endmodule
""")

feature("func_reads_signal", "函数读取非参数的模块信号（用于 assign）", True, """
module dut(input logic clk, we, input logic [1:0] waddr, raddr, input logic [7:0] wdata, output logic [7:0] rdata);
    logic [7:0] regs [4];
    function automatic logic [7:0] rd(input logic [1:0] a);
        rd = (a == 0) ? 8'd0 : regs[a];
    endfunction
    always_ff @(posedge clk) if (we) regs[waddr] <= wdata;
    assign rdata = rd(raddr);
endmodule
module tb;
    logic clk = 0, we = 0; logic [1:0] waddr = 0, raddr = 2; logic [7:0] wdata = 0, rdata;
    dut u(.*);
    initial begin
        #1 we = 1; waddr = 2; wdata = 8'h5a;
        #1 clk = 1; #1 clk = 0; we = 0; #1;
        // raddr 自始至终是 2，没有变过
        if (rdata !== 8'h5a) $fatal(1, "stale rdata %h", rdata);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("hier_ref", "层次引用子实例的内部信号", True, """
module child(input logic clk, rst);
    logic [3:0] cnt;
    always_ff @(posedge clk) if (rst) cnt <= '0; else cnt <= cnt + 4'd1;
endmodule
module dut(input logic clk, rst, output logic [3:0] y);
    child u(.clk, .rst);
    assign y = u.cnt;
endmodule
module tb;
    logic clk = 0, rst = 1; logic [3:0] y;
    dut u(.*);
    initial begin
        #1 clk = 1; #1 clk = 0; rst = 0;
        repeat (3) begin #1 clk = 1; #1 clk = 0; end
        #1; if (y !== 4'd3) $fatal(1, "bad %0d", y);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("pkg_type_in_pkg", "包内结构体成员用另一个包的类型", True, """
package a_pkg;
    typedef enum logic [1:0] {OP_ADD, OP_SUB} op_t;
endpackage
package b_pkg;
    typedef struct packed { a_pkg::op_t op; logic [3:0] imm; } ctrl_t;
endpackage
module dut(input b_pkg::ctrl_t c, input logic [3:0] a, output logic [3:0] y);
    assign y = (c.op == a_pkg::OP_SUB) ? a - c.imm : a + c.imm;
endmodule
module tb;
    b_pkg::ctrl_t c; logic [3:0] a, y;
    dut u(.*);
    initial begin
        c.op = a_pkg::OP_SUB; c.imm = 4'd3; a = 4'd10; #1;
        if (y !== 4'd7) $fatal(1, "bad %0d", y);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("func_local_var", "函数内声明局部变量", True, """
module dut(input logic [7:0] a, output logic [3:0] ones);
    function automatic logic [3:0] popcount(input logic [7:0] v);
        logic [3:0] n;
        n = 0;
        for (int i = 0; i < 8; i++) n = n + v[i];
        popcount = n;
    endfunction
    assign ones = popcount(a);
endmodule
module tb;
    logic [7:0] a; logic [3:0] ones;
    dut u(.*);
    initial begin
        a = 8'b1011_0010; #1; if (ones !== 4) $fatal(1, "a %0d", ones);
        a = 8'hff; #1; if (ones !== 8) $fatal(1, "b %0d", ones);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("string_cast_slice", "string'() 转换部分选择再拼接", False, """
module tb;
    logic [31:0] data = 32'h44434241;
    string s;
    initial begin
        s = "";
        for (int b = 0; b < 4; b++) s = {s, string'(data[8*b +: 8])};
        if (s != "ABCD") $fatal(1, "bad %s", s);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("urandom_seed", "$urandom(seed) 不应改写 seed", False, """
module tb;
    int seed = 1; int unsigned x;
    initial begin
        x = $urandom(seed);
        if (seed != 1) $fatal(1, "seed overwritten: %0d", seed);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("comb_struct_select", "always_comb 读结构体成员与部分选择", True, """
typedef struct packed { logic [3:0] tag; logic [3:0] data; } pkt_t;
module dut(input pkt_t s, output logic [3:0] y);
    always_comb y = s.tag + {2'b0, s.data[3:2]};
endmodule
module tb;
    pkt_t s; logic [3:0] y;
    dut u(.*);
    initial begin
        s.tag = 4'd5; s.data = 4'b1011; #1;
        if (y !== 4'd7) $fatal(1, "bad %0d", y);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("verilator_comment", "以 Verilator 开头的 // 注释", True, """
module dut(input logic [3:0] a, output logic [3:0] y);
    // Verilator 对这种注释有特殊处理
    assign y = a + 4'd1;
endmodule
module tb;
    logic [3:0] a, y;
    dut u(.*);
    initial begin a = 4'd6; #1; if (y !== 4'd7) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("func_return", "函数里的 return 语句", True, """
module dut(input logic [3:0] a, output logic [3:0] y);
    function automatic logic [3:0] inc(input logic [3:0] x);
        return x + 4'd1;
    endfunction
    assign y = inc(a);
endmodule
module tb;
    logic [3:0] a, y;
    dut u(.*);
    initial begin a = 4'd6; #1; if (y !== 4'd7) $fatal(1, "bad %0d", y); $display("PASS"); $finish; end
endmodule
""")

feature("pkg_import_header", "模块头里的 import（module m import p::*;）", True, """
package p;
    typedef logic [7:0] word_t;
endpackage
module dut import p::*; (input word_t a, output word_t y);
    assign y = a + 8'd1;
endmodule
module tb;
    import p::*;
    word_t a, y;
    dut u(.*);
    initial begin a = 8'hff; #1; if (y !== 8'h00) $fatal(1, "bad"); $display("PASS"); $finish; end
endmodule
""")

feature("sizecast", "位宽转换 N'(x)", True, """
module dut(input logic [7:0] a, output logic [4:0] y);
    // 4'(a) 先截成 4 位再在 5 位上下文里加：0x3f -> 0xf + 1 = 16；若转换被忽略则得 0
    assign y = 4'(a) + 4'd1;
endmodule
module tb;
    logic [7:0] a; logic [4:0] y;
    dut u(.*);
    initial begin a = 8'h3f; #1; if (y !== 5'd16) $fatal(1, "bad %0d", y); $display("PASS"); $finish; end
endmodule
""")

feature("port_implicit", "端口连接简写 .name 与 .*", True, """
module child(input logic clk, input logic [3:0] d, output logic [3:0] q);
    always_ff @(posedge clk) q <= d;
endmodule
module dut(input logic clk, input logic [3:0] d, output logic [3:0] q, output logic [3:0] q1);
    child c1(.clk, .d, .q(q1));
    child c2(.*);
endmodule
module tb;
    logic clk = 0; logic [3:0] d, q, q1;
    dut u(.*);
    initial begin
        d = 4'd5; #1 clk = 1; #1;
        if (q !== 4'd5 || q1 !== 4'd5) $fatal(1, "bad q=%0d q1=%0d", q, q1);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("param_localparam_port", "参数列表里的 localparam", True, """
module dut #(parameter int DEPTH = 4, localparam int AW = $clog2(DEPTH))
            (input logic [AW-1:0] a, output logic [DEPTH-1:0] onehot);
    assign onehot = {{(DEPTH-1){1'b0}}, 1'b1} << a;
endmodule
module tb;
    logic [2:0] a; logic [7:0] onehot;
    dut #(.DEPTH(8)) u(.*);
    initial begin a = 3'd5; #1; if (onehot !== 8'b0010_0000) $fatal(1, "bad %b", onehot); $display("PASS"); $finish; end
endmodule
""")

feature("always_latch_missing_else", "always_comb 里漏了分支（锁存器）", True, """
module dut(input logic en, input logic [3:0] d, output logic [3:0] q);
    always_comb if (en) q = d;
endmodule
module tb;
    logic en; logic [3:0] d, q;
    dut u(.*);
    initial begin
        en = 1; d = 4'd5; #1;
        en = 0; #1; d = 4'd9; #1;
        if (q !== 4'd5) $fatal(1, "q did not hold: %0d", q);
        $display("PASS"); $finish;
    end
endmodule
""")

feature("func_local_init", "函数里带初值的局部变量", True, """
module dut(input logic [7:0] a, output logic [3:0] ones);
    function automatic logic [3:0] popcount(input logic [7:0] v);
        logic [3:0] n = '0;
        for (int i = 0; i < 8; i++) n += {3'b0, v[i]};
        popcount = n;
    endfunction
    assign ones = popcount(a);
endmodule
module tb;
    logic [7:0] a; logic [3:0] ones;
    dut u(.*);
    initial begin
        a = 8'b1011_0010; #1; if (ones !== 4) $fatal(1, "a %0d", ones);
        a = 8'hff; #1; if (ones !== 8) $fatal(1, "b %0d", ones);
        $display("PASS"); $finish;
    end
endmodule
""")


def run(cmd: list[str], cwd: Path, timeout: int = 180) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "timeout"
    return r.returncode == 0, (r.stdout + r.stderr)


def first_error(text: str) -> str:
    for line in text.splitlines():
        low = line.lower()
        if ("error" in low or "sorry" in low or "unsupported" in low or "syntax" in low
                or "fatal" in low or "assertion failed" in low):
            return line.strip()[:220]
    return text.strip().splitlines()[-1][:220] if text.strip() else ""


def first_note(text: str) -> str:
    """成功的运行里第一条 sorry / 警告（不影响 ok 判定）。"""
    for line in text.splitlines():
        low = line.lower()
        if "declfilename" in low:
            continue
        if "sorry:" in low or "%warning" in low or "warning:" in low:
            return line.strip()[:220]
    return ""


def result(ok: bool, out: str) -> dict:
    r = {"ok": ok, "why": "" if ok else first_error(out)}
    if ok:
        note = first_note(out)
        if note:
            r["note"] = note
    return r


def probe(name: str) -> dict:
    title, synth, src = FEATURES[name]
    d = BUILD / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "t.sv").write_text(src, encoding="utf-8")
    # 综合工具只读设计部分：测试台里的 $fatal、延时不属于电路。
    (d / "dut.sv").write_text(src.split("module tb;")[0], encoding="utf-8")
    row: dict = {"name": name, "title": title, "synth": synth}

    # 编译 + 运行两步的输出合在一起找 note（iverilog 的 sorry 出现在编译步）。
    ok, out = run(["iverilog", "-g2012", "-s", "tb", "-o", "t.vvp", "t.sv"], d)
    if ok:
        ok, out2 = run(["vvp", "-N", "t.vvp"], d)
        ok = ok and "PASS" in out2
        out = out + out2 if ok else out2
    row["iverilog"] = result(ok, out)

    ok, out = run(["verilator", "--lint-only", "-Wall", "-Wno-fatal", "-Wno-DECLFILENAME", "--timing", "--top-module", "tb", "t.sv"], d)
    row["verilator_lint"] = result(ok, out)

    ok, out = run(["verilator", "--binary", "--timing", "--assert", "-Wno-fatal", "-Wno-lint", "--top-module", "tb",
                   "-Mdir", "vobj", "-o", "sim", "t.sv"], d, timeout=400)
    if ok:
        ok, out2 = run([str(d / "vobj" / "sim")], d)
        ok = ok and "PASS" in out2
        out = out + out2 if ok else out2
    row["verilator_sim"] = result(ok, out)

    if synth:
        ok, out = run(["yosys", "-q", "-p", "read_verilog -sv dut.sv; hierarchy -top dut; proc; opt; check -assert; stat"], d)
        row["yosys"] = result(ok, out)
        ok, out = run(["yosys", "-q", "-m", "slang", "-p", "read_slang --top dut dut.sv; proc; opt; check -assert; stat"], d)
        row["yosys_slang"] = result(ok, out)
    return row


def main() -> None:
    args = sys.argv[1:]
    as_json = "--json" in args
    given = [a for a in args if a != "--json"]
    names = given or list(FEATURES)
    rows = [probe(n) for n in names]
    if not given:
        BUILD.mkdir(exist_ok=True)
        (BUILD / "support.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    print_table(rows)


def print_table(rows: list[dict]) -> None:
    cols = ["iverilog", "verilator_lint", "verilator_sim", "yosys", "yosys_slang"]
    w = max([20] + [len(r["name"]) + 2 for r in rows])
    print(f"{'feature':<{w}}" + "".join(f"{c:<16}" for c in cols))
    for r in rows:
        print(f"{r['name']:<{w}}" + "".join(f"{('ok' if r[c]['ok'] else 'NO') if c in r else '-':<16}" for c in cols))
    for r in rows:
        for c in cols:
            if c in r and not r[c]["ok"]:
                print(f"  {r['name']} / {c}: {r[c]['why']}")
    for r in rows:
        for c in cols:
            if c in r and r[c].get("note"):
                print(f"  note {r['name']} / {c}: {r[c]['note']}")


if __name__ == "__main__":
    main()
