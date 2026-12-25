// ECP5 里的 PLL，只有仿真用：Yosys 只带了一个空壳。输出多快照参数算，ecppll 给的数要是不对，仿真里就看得见。
// 通电以后先忽快忽慢地走 10 微秒，然后才稳下来，再把 LOCK 拉高
`timescale 1ns/1ps
module EHXPLLL #(
    parameter PLLRST_ENA = "", INTFB_WAKE = "", STDBY_ENABLE = "", DPHASE_SOURCE = "", OUTDIVIDER_MUXA = "", OUTDIVIDER_MUXB = "", OUTDIVIDER_MUXC = "",
              OUTDIVIDER_MUXD = "", CLKOP_ENABLE = "", FEEDBK_PATH = "",
    parameter int CLKI_DIV = 1, CLKFB_DIV = 1, CLKOP_DIV = 1, CLKOP_CPHASE = 0, CLKOP_FPHASE = 0
) (
    input  logic CLKI, CLKFB, RST, STDBY, PHASESEL0, PHASESEL1, PHASEDIR, PHASESTEP, PHASELOADREG, PLLWAKESYNC, ENCLKOP, ENCLKOS, ENCLKOS2, ENCLKOS3,
    output logic CLKOP, CLKOS, CLKOS2, CLKOS3, CLKINTFB, LOCK, INTLOCK, REFCLK
);
    real half = 9.0, start, period;
    initial begin
        CLKOP = 1'b0;
        forever #(half) CLKOP = ~CLKOP;
    end
    initial begin
        LOCK = 1'b0;
        if (FEEDBK_PATH != "CLKOP") $fatal(1, "FAIL  EHXPLLL：模型只认得从 CLKOP 反馈的接法");
        repeat (250) begin
            @(posedge CLKI);
            half = 3.0 + 0.1 * real'($urandom_range(200));
        end
        start = $realtime;
        @(posedge CLKI);
        period = $realtime - start;                         // 量一个输入周期
        half   = period * CLKI_DIV / CLKFB_DIV / 2.0;       // 输出 = 输入 ÷ CLKI_DIV × CLKFB_DIV
        if (1000.0 / (2.0 * half) * CLKOP_DIV < 400.0 || 1000.0 / (2.0 * half) * CLKOP_DIV > 800.0) $fatal(1, "FAIL  EHXPLLL：里面的振荡器要在 400 - 800 MHz 之间");
        repeat (50) @(posedge CLKI);
        LOCK = 1'b1;
    end
endmodule
