// 主从 D 触发器：两个 D 锁存器前后串起来，一个在 clk 为 0 时透明，一个在 clk 为 1 时透明。
// 任何时刻至多有一个是透明的，所以 d 不能一路通到 q；q 只在 clk 从 0 变 1 的那一刻换成新值。
`timescale 1ns/1ps
module dff_ms (
    input  logic d,
    input  logic clk,
    output wire  q,
    output wire  qn
);
    wire clkn, m;

    not #1 g0 (clkn, clk);

    d_latch master (.d (d), .en (clkn), .q (m), .qn ());     // clk = 0：主锁存器跟着 d 走
    d_latch slave  (.d (m), .en (clk),  .q (q), .qn (qn));   // clk = 1：从锁存器把主锁存器里的值送出去
endmodule
