// 同一个 d、同一个 clk，分别接到一个 D 锁存器和一个 D 触发器上，好把两者的输出放在一张波形里比较。
`timescale 1ns/1ps
module latch_vs_ff (
    input  logic d,
    input  logic clk,
    output wire  q_latch,
    output wire  q_ff
);
    d_latch u_latch (.d (d), .en (clk), .q (q_latch), .qn ());
    dff_ms  u_ff    (.d (d), .clk (clk), .q (q_ff),   .qn ());
endmodule
