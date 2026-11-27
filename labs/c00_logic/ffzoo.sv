// 触发器一家。每一种都是“一个 D 触发器，前面加一点逻辑”，写成 RTL 只有两三行。
// 最后的 ffzoo 把它们接到同一个时钟上，方便放进一张波形里比较。

// 最基本的 D 触发器：每个时钟上升沿把 d 存进 q
module ff_d (input logic clk, input logic d, output logic q);
    always_ff @(posedge clk) q <= d;
endmodule

// 带使能：en 为 1 才更新，否则保持
module ff_en (input logic clk, input logic en, input logic d, output logic q);
    always_ff @(posedge clk)
        if (en) q <= d;
endmodule

// 同步复位：rst 为 1 时，在时钟沿清零
module ff_srst (input logic clk, input logic rst, input logic d, output logic q);
    always_ff @(posedge clk) begin
        if (rst) q <= 1'b0;
        else     q <= d;
    end
endmodule

// 异步复位：rst 一变成 1 就清零，不等时钟
module ff_arst (input logic clk, input logic rst, input logic d, output logic q);
    always_ff @(posedge clk or posedge rst) begin
        if (rst) q <= 1'b0;
        else     q <= d;
    end
endmodule

// T 触发器（toggle）：t 为 1 时翻转，为 0 时保持
module ff_t (input logic clk, input logic rst, input logic t, output logic q);
    always_ff @(posedge clk) begin
        if (rst)    q <= 1'b0;
        else if (t) q <= ~q;
    end
endmodule

// JK 触发器：00 保持，01 清零，10 置 1，11 翻转
module ff_jk (input logic clk, input logic rst, input logic j, input logic k, output logic q);
    always_ff @(posedge clk) begin
        if (rst) q <= 1'b0;
        else case ({j, k})
            2'b01:   q <= 1'b0;
            2'b10:   q <= 1'b1;
            2'b11:   q <= ~q;
            default: q <= q;
        endcase
    end
endmodule

// D 锁存器（不是触发器）：en 为 1 时透明。always_latch 表示“我就是要一个锁存器”
module latch_d (input logic en, input logic d, output logic q);
    always_latch
        if (en) q = d;
endmodule

module ffzoo (
    input  logic clk,
    input  logic rst,       // 给同步复位的几个用
    input  logic arst,      // 给异步复位的那个用（测试台里它和 rst 是同一个信号）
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
    ff_d    u_d    (.clk (clk), .d (d), .q (q_d));
    ff_en   u_en   (.clk (clk), .en (en), .d (d), .q (q_en));
    ff_srst u_srst (.clk (clk), .rst (rst), .d (d), .q (q_srst));
    ff_arst u_arst (.clk (clk), .rst (arst), .d (d), .q (q_arst));
    ff_t    u_t    (.clk (clk), .rst (rst), .t (d), .q (q_t));                  // 把 d 当作 t
    ff_jk   u_jk   (.clk (clk), .rst (rst), .j (d), .k (en), .q (q_jk));        // j = d，k = en
    latch_d u_lat  (.en (clk), .d (d), .q (q_latch));                           // 用 clk 当使能，和触发器对照
endmodule
