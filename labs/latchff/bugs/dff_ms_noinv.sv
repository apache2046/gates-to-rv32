// 主从 D 触发器：两个 D 锁存器一前一后
`timescale 1ns/1ps
module dff_ms #(parameter D = 1) (
    input  logic d,
    input  logic clk,
    output wire  q,
    output wire  qn
);
    wire m;

    d_latch #(.D(D)) master (.d(d), .en(clk), .q(m), .qn());
    d_latch #(.D(D)) slave  (.d(m), .en(clk), .q(q), .qn(qn));
endmodule
