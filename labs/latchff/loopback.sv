// 想要“每来一次时钟，翻转一次”：把输出取反，接回自己的输入。一份用锁存器，一份用触发器
`timescale 1ns/1ps
module loopback (
    input  logic clk,
    input  logic rst,           // 为 1 时送进去的是 0，好有一个确定的起点
    output wire  q_latch,
    output wire  q_ff
);
    wire next_latch, next_ff;

    nor #1 g1 (next_latch, q_latch, rst);        // rst = 0 时就是 ~q_latch
    d_latch u_latch (.d(next_latch), .en(clk), .q(q_latch), .qn());

    nor #1 g2 (next_ff, q_ff, rst);
    dff_ms u_ff (.d(next_ff), .clk(clk), .q(q_ff), .qn());
endmodule
