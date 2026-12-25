// 两只触发器直接相连，中间一个门也没有。时钟到右边那只，路上多花 LATE ns
`timescale 1ns/1ps
module hold #(parameter LATE = 0) (
    input  logic clk,
    input  logic d,
    output wire  q1,
    output wire  q2
);
    wire clk2;

    buf #LATE g (clk2, clk);                    // 缓冲器：输出等于输入，只是晚一点

    dff_ms u1 (.d(d),  .clk(clk),  .q(q1), .qn());
    dff_ms u2 (.d(q1), .clk(clk2), .q(q2), .qn());
endmodule
