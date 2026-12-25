// 触发器一家：每一种都是一只 D 触发器，前面加一点决定“下一个值”的逻辑。
// 最后的 ffzoo 把它们接到同一个时钟和同一组输入上，好放进一张波形里比较
`timescale 1ns/1ps

// D：每个上升沿，把 d 存进 q
module ff_d (input logic clk, input logic d, output logic q);
    always_ff @(posedge clk) q <= d;
endmodule

// 带使能：en 为 1 才存，为 0 就保持
module ff_en (input logic clk, input logic en, input logic d, output logic q);
    always_ff @(posedge clk)
        if (en) q <= d;
endmodule

// 同步复位：rst 为 1 时，等到时钟沿再清零
module ff_srst (input logic clk, input logic rst, input logic d, output logic q);
    always_ff @(posedge clk)
        if (rst) q <= 1'b0;
        else     q <= d;
endmodule

// 异步复位：rst 一变成 1 就清零，不等时钟
module ff_arst (input logic clk, input logic rst, input logic d, output logic q);
    always_ff @(posedge clk or posedge rst)
        if (rst) q <= 1'b0;
        else     q <= d;
endmodule

// T（toggle，翻转）：t 为 1 就翻转，为 0 就保持
module ff_t (input logic clk, input logic rst, input logic t, output logic q);
    always_ff @(posedge clk)
        if (rst)    q <= 1'b0;
        else if (t) q <= ~q;
endmodule

// JK：00 保持，01 清零，10 置 1，11 翻转
module ff_jk (input logic clk, input logic rst, input logic j, input logic k, output logic q);
    always_ff @(posedge clk)
        if (rst)         q <= 1'b0;
        else if (j & k)  q <= ~q;
        else if (j)      q <= 1'b1;
        else if (k)      q <= 1'b0;
endmodule

// D 锁存器，放在这里作对照：en 为 1 的整段时间都透明。always_latch 的意思是“我就是要一个锁存器”
module latch_d (input logic en, input logic d, output logic q);
    always_latch
        if (en) q = d;
endmodule

module ffzoo (
    input  logic clk,
    input  logic rst,
    input  logic arst,          // 只给异步复位的那一只；测试台里它和 rst 接在一起
    input  logic en,
    input  logic d,
    output logic q_d,
    output logic q_en,
    output logic q_srst,
    output logic q_arst,
    output logic q_t,
    output logic q_jk,
    output logic q_latch
);
    ff_d    u_d    (.clk(clk), .d(d), .q(q_d));
    ff_en   u_en   (.clk(clk), .en(en), .d(d), .q(q_en));
    ff_srst u_srst (.clk(clk), .rst(rst), .d(d), .q(q_srst));
    ff_arst u_arst (.clk(clk), .rst(arst), .d(d), .q(q_arst));
    ff_t    u_t    (.clk(clk), .rst(rst), .t(d), .q(q_t));              // 把 d 当成 t 用
    ff_jk   u_jk   (.clk(clk), .rst(rst), .j(d), .k(en), .q(q_jk));     // j 接 d，k 接 en
    latch_d u_lat  (.en(clk), .d(d), .q(q_latch));                      // 使能接 clk，和触发器对照
endmodule
