#!/usr/bin/env python3
"""引脚表 computer/pins.csv 只有一份，别处要用的都从它生成。

    python3 -B pins.py                打印 nextpnr 的约束文件 .pcf
    python3 -B pins.py --package      打印 U1 的仿真模型 sim/parts/ice40up5k_sg48.sv
    python3 -B pins.py --check        核对：rtl/g1_fpga.sv 和 rtl/g1_chip.sv 的端口（名字、方向、一个不多一个不少），上面那个模型是不是最新的

表里的 RST_N、DONE 是配置电路专用的引脚（CRESET_B、CDONE），设计里没有它们，也不写进 .pcf。
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP = HERE.parent
DEDICATED = {"CDONE", "CRESET_B"}
# 引脚表里的方向 → 顶层端口的方向。灯是只拉低、不读回来的开漏输出，写成 output
WANT = {"in": "input", "out": "output", "io": "inout", "od": "inout"}


def table() -> list[dict]:
    with open(COMP / "pins.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def signals() -> list[dict]:
    return [r for r in table() if r["dir"] != "power" and r["ice40"] not in DEDICATED]


def pcf() -> str:
    out = ["# 由 pins.py 从 computer/pins.csv 生成。set_io 名字 引脚号"]
    out += [f"set_io {r['net']:<12} {r['pin']:>2}" for r in signals()]                       # 后面不能写注释：icebox_vlog 不认
    out += ["# 要跑多快，MHz：达不到，nextpnr 就报错停下，不生成位流", "set_frequency CLK25 25", "set_frequency u_chip.clk 12.5"]
    return "\n".join(out) + "\n"


# ───────────────────────── U1 的仿真模型 ─────────────────────────
HEAD = """\
// U1：iCE40UP5K-SG48，里面装着小电脑 G1。每只脚一个端口，次序就是引脚的编号，49 是底下的大焊盘。由 fpga/pins.py --package 生成，不要手改。
// 装的是模块 g1_fpga：可以是 rtl/g1_fpga.sv，也可以是从位流读回来的门级网表，名字和端口都一样。
//
// 上电以后它先不是 G1，而是一片空的 FPGA，自己去 flash 里取位流（依据：Lattice FPGA-TN-02001 的 3.4、3.5 两版，和数据手册 FPGA-DS-02008-2.4）：
//   电源：1.2 V 要先来，3.3 V 后来；电源都稳了以后，CRESET_B 至少还要低 200 纳秒。没有人给它这一下，它就不动
//   CRESET_B 低：全部引脚松手，只有很弱的上拉；CDONE 拉低
//   CRESET_B 升高：看一眼 SPI_SS，是高就当主设备。等 1.2 毫秒 → 送 AB 把 flash 叫醒 → 至少 10 微秒以后送 0B，从地址 0 读 104 161 个字节
//   读到的不对（没有 7E AA 99 7E 开头）：CDONE 一直是低，机器不动。这样，接错一根 SPI 线，灯就不亮
//   读完：送 B9，让 flash 睡觉（icepack 不加 -s 就是这样）→ CDONE 松手 → 再走 17 个时钟，普通引脚交给设计 → 走满 49 个，四根 SPI 线也交出去
// 所以设计对 flash 说的第一句话必须是 AB，不然 flash 听不见。+nosleep：位流是用 icepack -s 做的，不送 B9。
// 位流有一百多万位，一位一位送要仿真很久，所以默认只取头 256 个字节；+fullconfig 全部取完，并且逐个和 +bitstream=文件（$readmemh，每行一个字节）比较。
// 每配置一次，所有触发器、所有 RAM 都回到位流里写的初值，等于换了一颗新的芯片。所以这里预备了 ROUNDS 份设计，每次配置用新的一份；
// 没有轮到的和用过的都没有时钟，不费仿真的时间。
`timescale 1ns/1ps
module ice40up5k_sg48 #(
    parameter realtime CLEAR  = 1_200_000.0,         // 清空配置存储器要多久
    parameter realtime BIT    = 83.0,                // 配置时钟大约 12 MHz
    parameter int      ROUNDS = 3
) (
"""
BODY = """\
);
    // ── 电源和复位 ── 少一路电源都不工作
    wire power = (@POWER@);
    logic    seen_low = 1'b0, armed = 1'b0;                           // 电源稳了以后，CRESET_B 低过；低得够久，又升起来了
    realtime t_low = 0;
    wire     reset = !(power && armed);
    always @(posedge p22_spi_vccio1 or posedge p24_vpp_2v5)
        if (p5_vcc !== 1'b1 || p30_vcc !== 1'b1) $fatal(1, "FAIL  U1：%0t，3.3 V 比 1.2 V 先来了，次序反了", $realtime);
    always @(power or p8_creset_b) begin
        if (!power) begin
            seen_low = 1'b0;
            armed    = 1'b0;
        end else if (p8_creset_b === 1'b0) begin
            seen_low = 1'b1;
            armed    = 1'b0;
            t_low    = $realtime;
        end else if (p8_creset_b === 1'b1) begin
            if (!seen_low)                   $display("U1：%0t，电源稳了，CRESET_B 却已经是高的：没有人给它复位，它不会开始配置", $realtime);
            else if ($realtime - t_low >= 200.0) armed = 1'b1;
        end else
            armed = 1'b0;
    end

    // ── 配置 ──
    logic       cdone = 1'b0, user = 1'b0, user_spi = 1'b0, master = 1'b0;     // user、user_spi：普通引脚、四根 SPI 线交给设计了
    bit         nosleep;
    int         round = 0;                                            // 这是第几次配置
    logic       cs_n = 1'b1, sck = 1'b1, so = 1'b1;
    logic [7:0] want [0:104160];
    logic [31:0] window;
    logic [7:0] b;
    bit         full, compare, preamble;
    string      path;
    int         n_bytes;
    initial begin
        nosleep = $test$plusargs("nosleep") != 0;
        full    = $test$plusargs("fullconfig") != 0;
        compare = $value$plusargs("bitstream=%s", path) != 0;
        if (compare) $readmemh(path, want);
    end
    task automatic byte_out(input logic [7:0] d);                     // 模式 3：时钟平时是高的，下降沿换数据，上升沿采样
        for (int i = 7; i >= 0; i--) begin
            sck = 1'b0;
            so  = d[i];
            #(BIT / 2.0);
            sck = 1'b1;
            #(BIT / 2.0);
        end
    endtask
    task automatic byte_in();
        for (int i = 7; i >= 0; i--) begin
            sck = 1'b0;
            #(BIT / 2.0);
            b[i] = p17_iob_33b_spi_si;
            sck = 1'b1;
            #(BIT / 2.0);
        end
    endtask
    always begin : configure
        cdone = 1'b0; user = 1'b0; user_spi = 1'b0; master = 1'b0; cs_n = 1'b1; sck = 1'b1; so = 1'b1;
        wait (!reset);
        #(1_000.0);
        if (p16_iob_35b_spi_ss !== 1'b1) begin
            $display("U1：复位松开的时候 SPI_SS 不是高电平（%b），当从设备等别人来配置", p16_iob_35b_spi_ss);
            @(posedge reset);
        end else begin
            #(CLEAR);
            master = 1'b1;
            #(BIT);
            cs_n = 1'b0; #(BIT); byte_out(8'hab); #(BIT); cs_n = 1'b1;
            #(10_000.0);
            cs_n = 1'b0; #(BIT); byte_out(8'h0b); byte_out(8'h00); byte_out(8'h00); byte_out(8'h00); byte_out(8'h00);
            preamble = 1'b0;
            window   = 32'd0;
            n_bytes  = full ? 104161 : 256;
            for (int i = 0; i < n_bytes; i++) begin
                byte_in();
                window = {window[23:0], b};
                if (window === 32'h7e_aa_99_7e) preamble = 1'b1;
                if (compare && b !== want[i]) begin
                    $display("U1：位流的第 %0d 个字节读到 %h，应该是 %h", i, b, want[i]);
                    preamble = 1'b0;
                    i = n_bytes;
                end
            end
            #(BIT); cs_n = 1'b1;
            if (!preamble) begin
                $display("U1：flash 开头没有读到正确的位流，CDONE 不会亮");
                @(posedge reset);
            end else begin
                if (!nosleep) begin #(BIT); cs_n = 1'b0; #(BIT); byte_out(8'hb9); #(BIT); cs_n = 1'b1; end
                #(BIT);
                round++;
                if (round > ROUNDS) $fatal(1, "FAIL  U1：第 %0d 次配置了，只预备了 %0d 份设计：把 ROUNDS 改大", round, ROUNDS);
                cdone = 1'b1;
                for (int i = 0; i < 49; i++) begin
                    if (i == 17) user = 1'b1;
                    sck = 1'b0; #(BIT / 2.0); sck = 1'b1; #(BIT / 2.0);
                end
                master   = 1'b0;
                user_spi = 1'b1;
                @(posedge reset);
            end
        end
    end
    always @(posedge reset) begin                                     // 随时可能按下复位键：从头再来
        disable configure;
        cdone = 1'b0; user = 1'b0; user_spi = 1'b0; master = 1'b0; cs_n = 1'b1; sck = 1'b1; so = 1'b1;
    end
    assign p7_cdone           = (power && !cdone) ? 1'b0 : 1'bz;
    assign p14_iob_32a_spi_so = master ? so   : 1'bz;
    assign p15_iob_34a_spi_sck = master ? sck : 1'bz;
    assign p16_iob_35b_spi_ss = master ? cs_n : 1'bz;

    // ── 引脚 ── 交给设计之前只有很弱的上拉；交给设计之后，每根都是直通的。
    // 只进、只出的脚写成单方向的 assign，能进能出的才用双向的开关 tranif1：开关会把两边的线拴成一片，
    // 时钟也这样接的话，它每跳一下，仿真器都要把整片重算一遍，整块板慢一倍还多
@WEAK@
    for (genvar k = 0; k < ROUNDS; k++) begin : g_round
        wire now = user && (round == k + 1), now_spi = user_spi && (round == k + 1);
"""


def port(r: dict) -> str:
    return f"p{r['pin']}_{r['ice40'].lower()}"


def package() -> str:
    rows = table()
    used = signals()
    w = max(len(port(r)) for r in rows)
    out = [HEAD.rstrip("\n")]
    for i, r in enumerate(rows):
        kind = "input" if r["dir"] == "power" else "inout"
        out.append(f"    {kind} wire {port(r)}{',' if i + 1 < len(rows) else ' '}{' ' * (w - len(port(r)))}   // {r['net']:<11} {r['what']}")
    power = [f"{port(r)} === 1'b{0 if r['net'] == 'GND' else 1}" for r in rows if r["dir"] == "power"]
    wrapped = ""
    for i in range(0, len(power), 3):
        wrapped += (" &&\n                  " if i else "") + " && ".join(power[i:i + 3])
    nets = [r["net"] for r in used]
    ready = {r["net"]: "_spi" if "_SPI_" in r["ice40"] else "" for r in used}
    weak = [f"    assign (highz0, weak1) {port(r):<{w}} = (power && !user{ready[r['net']]}) ? 1'b1 : 1'bz;" for r in used if not r["ice40"].startswith("RGB")]
    out.append(BODY.replace("@POWER@", wrapped).replace("@WEAK@", "\n".join(weak)).rstrip("\n"))
    out += ["        wire " + ", ".join(nets[i:i + 9]) + ";" for i in range(0, len(nets), 9)]
    for r in used:
        n, now = r["net"], "now" + ready[r["net"]]
        if r["dir"] == "in":
            out.append(f"        assign {n:<{w}} = {now} ? {port(r)} : 1'bz;")
        elif r["dir"] == "out" or r["group"] == "led":
            out.append(f"        assign {port(r):<{w}} = {now} ? {n} : 1'bz;")
        else:
            out.append(f"        tranif1 u_{n.lower():<12} ({port(r)}, {n}, {now});")
    out.append("        g1_fpga u_design (")
    cons = [f".{n}({n})" if n != "CLK25" else ".CLK25(CLK25 && now)" for n in nets]
    out.append(",\n".join("            " + ", ".join(cons[i:i + 5]) for i in range(0, len(cons), 5)))
    out += ["        );", "    end", "endmodule", ""]
    return "\n".join(out)


def split() -> dict[str, str]:
    """g1_chip 的端口：一只脚拆成 x_i、x_o、x_oe，规矩写在 rtl/g1_chip.sv 开头"""
    out = {}
    for r in table():
        x = r["net"].lower()
        if r["dir"] == "power":
            continue
        if r["dir"] in ("in", "io") or r["group"] == "ps2":
            out[f"{x}_i"] = "input"
        if r["dir"] in ("out", "io"):
            out[f"{x}_o"] = "output"
        if r["dir"] in ("io", "od") or x in ("qspi_sck", "flash_cs_n", "psram_cs_n"):
            out[f"{x}_oe"] = "output"
    return out


def compare(module: str, want: dict[str, str]) -> list[str]:
    text = re.sub(r"//.*", "", (COMP / f"rtl/{module}.sv").read_text(encoding="utf-8"))
    at = text.index(f"module {module}")
    head = text[at:text.index(");", text.index(") (", at))]
    have = {n: d for d, n in re.findall(r"\b(input|output|inout)\s+(?:wire|logic)\s+(\w+)", head)}
    bad = [f"表里有、{module} 没有：{n}" for n in want if n not in have] + [f"{module} 有、表里没有：{n}" for n in have if n not in want]
    return bad + [f"{module} 的 {n} 方向不对：照表是 {want[n]}，写的是 {have[n]}" for n in want if n in have and have[n] != want[n]]


def check() -> int:
    outer = {r["net"]: "output" if r["group"] == "led" else WANT[r["dir"]] for r in signals()}
    bad = compare("g1_fpga", outer) + compare("g1_chip", split())
    model = COMP / "sim/parts/ice40up5k_sg48.sv"
    if not model.exists() or model.read_text(encoding="utf-8") != package():
        bad.append("sim/parts/ice40up5k_sg48.sv 不是最新的：make pins")
    print("\n".join("FAIL  " + b for b in bad) if bad else f"PASS  g1_fpga 的 {len(outer)} 个端口、g1_chip 的 {len(split())} 个端口、U1 的仿真模型，都和 pins.csv 一致")
    return 1 if bad else 0


if __name__ == "__main__":
    arg = sys.argv[1:]
    if arg == ["--check"]:
        sys.exit(check())
    if arg == ["--package"]:
        (COMP / "sim/parts/ice40up5k_sg48.sv").write_text(package(), encoding="utf-8")
        print("写好了 sim/parts/ice40up5k_sg48.sv")
    elif arg:
        print(__doc__)
        sys.exit(2)
    else:
        print(pcf(), end="")
