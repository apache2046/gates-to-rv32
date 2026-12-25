// T 触发器：t 为 1 时每个上升沿翻转，t 为 0 时保持；rst 为 1 时在上升沿清零。
// 触发器已经放好了，你只写“下一个值”
`timescale 1ns/1ps
module t_from_d (
    input  logic clk,
    input  logic rst,
    input  logic t,
    output logic q
);
    logic next;

    assign next = (q ^ t) & ~rst;       // 异或 1 是取反，异或 0 是不变；rst 为 1 时压成 0

    ff_d u (.clk(clk), .d(next), .q(q));
endmodule
