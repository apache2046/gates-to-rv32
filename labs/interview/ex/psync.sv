// 练习 psync：把一个脉冲送过时钟域
//   clk_a 域里，pulse_a 是一个 clk_a 周期宽的脉冲。clk_b 域里，pulse_b 要对应地高一个 clk_b 周期，不多也不少。
//   两个时钟没有任何关系，谁快谁慢都有可能。相邻两个 pulse_a 之间，至少隔 3 个 clk_b 周期。
//   除了仿真，还要过一道结构检查：信号过时钟域，必须直接来自一只触发器，
//   先过两只首尾相接的触发器，第一只的输出不许给别人用。两级同步器自己写，不要用现成的。
module psync (
    input  logic clk_a,
    input  logic rst_a,
    input  logic pulse_a,
    input  logic clk_b,
    input  logic rst_b,
    output logic pulse_b
);
    // 下面是最顺手的写法：把脉冲直接送进两级同步器，再取上升沿。它错在哪里？
    logic m, q, q_prev;
    always_ff @(posedge clk_b) begin
        m <= pulse_a;
        q <= m;
        if (rst_b) q_prev <= 1'b0;
        else       q_prev <= q;
    end
    assign pulse_b = q && !q_prev;

    logic unused;
    assign unused = &{clk_a, rst_a};
endmodule
