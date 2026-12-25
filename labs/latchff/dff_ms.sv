// 主从 D 触发器：两个 D 锁存器一前一后，一个在 clk 为 0 时开门，一个在 clk 为 1 时开门。
// 两扇门不会同时开，所以 d 走不到 q；q 只在 clk 从 0 变 1 的时候换成新值
`timescale 1ns/1ps
module dff_ms #(parameter D = 1) (
    input  logic d,
    input  logic clk,
    output wire  q,
    output wire  qn
);
    wire clkn, m;

    not #D g0 (clkn, clk);

    d_latch #(.D(D)) master (.d(d), .en(clkn), .q(m), .qn());      // clk = 0：跟着 d 走
    d_latch #(.D(D)) slave  (.d(m), .en(clk),  .q(q), .qn(qn));    // clk = 1：把 m 送出去
endmodule
