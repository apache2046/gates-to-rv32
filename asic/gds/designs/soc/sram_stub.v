// SRAM 宏的外壳：只有端口，没有内容。综合时它是一个黑盒子；仿真用的是工艺库里带行为的那一份。
(* blackbox *)
/* verilator lint_off DECLFILENAME */
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNDRIVEN */
module sky130_sram_1kbyte_1rw1r_32x256_8 (
`ifdef USE_POWER_PINS
    inout         vccd1,
    inout         vssd1,
`endif
    // 0 号口：读写
    input         clk0,
    input         csb0,
    input         web0,
    input  [3:0]  wmask0,
    input  [7:0]  addr0,
    input  [31:0] din0,
    output [31:0] dout0,
    // 1 号口：只读
    input         clk1,
    input         csb1,
    input  [7:0]  addr1,
    output [31:0] dout1
);
endmodule
