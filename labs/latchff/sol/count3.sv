// 三只 T 触发器搭一个三位计数器：en 为 1 时每个上升沿加 1，数到 7 之后回到 0；en 为 0 时停住。
// q2 是最高位，q0 是最低位
`timescale 1ns/1ps
module count3 (
    input  logic clk,
    input  logic rst,
    input  logic en,
    output logic q2,
    output logic q1,
    output logic q0
);
    logic t2, t1, t0;

    assign t0 = en;
    assign t1 = en & q0;        // 低位是 1，再加 1 就要进位，这一位才翻
    assign t2 = en & q0 & q1;   // 低两位都是 1 才轮到它

    ff_t u0 (.clk(clk), .rst(rst), .t(t0), .q(q0));
    ff_t u1 (.clk(clk), .rst(rst), .t(t1), .q(q1));
    ff_t u2 (.clk(clk), .rst(rst), .t(t2), .q(q2));
endmodule
