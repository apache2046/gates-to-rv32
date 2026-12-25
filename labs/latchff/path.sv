// 电路里最常见的一条路：触发器 → 组合逻辑 → 触发器
`timescale 1ns/1ps
module path (
    input  logic clk,
    input  logic d,
    output wire  q1,            // 左边那只触发器
    output wire  q2             // 右边那只触发器
);
    wire w, d2;

    dff_ms u1 (.d(d), .clk(clk), .q(q1), .qn());

    not #4 g1 (w,  q1);         // 两个很慢的反相器，代表中间的一大片组合逻辑：
    not #4 g2 (d2, w);          // 一共 8 ns，取反两次等于没动

    dff_ms u2 (.d(d2), .clk(clk), .q(q2), .qn());
endmodule
