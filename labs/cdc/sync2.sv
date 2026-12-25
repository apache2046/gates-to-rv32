// 两级同步器：把一个和 clk 没有关系的一位信号 d，变成可以在 clk 这个时钟域里放心使用的 q。
// d 必须直接来自一只触发器（或者一个引脚），中间不能有组合逻辑。
`ifdef CDC_SIM
`timescale 1ns/1ps
`endif
module sync2 (
    input  logic clk,
    input  logic d,
    output logic q
);
    logic m;                                // 第一级：可能进入亚稳态。除了下一只触发器，谁也不许用它

`ifndef CDC_SIM
    always_ff @(posedge clk) begin
        m <= d;
        q <= m;                             // 第二级：隔了整整一个周期才来看 m
    end
`else
    // 仿真用的模型（make … META=1）：记下 d 上一次变化的时刻和变化之前的值。
    // 时钟沿到来时 d 要是刚刚才变，第一级采到旧值还是新值，抛一次硬币
    logic    d_now, d_old;
    realtime t_d = 0;
    always @(d) begin
        d_old = d_now;
        d_now = d;
        t_d   = $realtime;
    end
    always_ff @(posedge clk) begin
        m <= cdc_sim::late($realtime - t_d) ? d_old : d;
        q <= m;
    end
`endif
endmodule
