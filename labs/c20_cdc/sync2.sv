// 两级同步器：把一个和 clk 无关的一位信号 d，变成可以在 clk 这个时钟域里放心使用的 q。
// d 必须直接来自一只触发器（或者一个引脚），中间不能有组合逻辑。
`ifdef CDC_SIM
`timescale 1ns/1ps
`endif
module sync2 (
    input  logic clk,
    input  logic d,
    output logic q
);
    logic m;            // 第一级：可能进入亚稳态。除了下面那只触发器，谁也不许用它

`ifdef CDC_SIM
    // 仿真用的模型：记下 d 上一次变化的时刻和变化之前的值。
    // 时钟沿到来时，d 如果是刚刚才变的，第一级采到旧值还是新值由 cdc_sim::late 抛硬币决定
    logic    d_now, d_old;
    realtime t_d = 0;
    always @(d) begin
        d_old = d_now;
        d_now = d;
        t_d   = $realtime;
    end
    always_ff @(posedge clk) begin
        if (cdc_sim::late($realtime - t_d)) m <= d_old;
        else                                m <= d;
    end
`else
    always_ff @(posedge clk) m <= d;
`endif

    always_ff @(posedge clk) q <= m;        // 第二级：给第一级留出一整个周期安定下来
endmodule
