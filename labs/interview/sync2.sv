// 两级同步器，练习 afifo 直接用它。d 必须直接来自另一个时钟的触发器，中间不能有组合逻辑
`ifdef CDC_SIM
`timescale 1ns/1ps
`endif
module sync2 (
    input  logic clk,
    input  logic d,
    output logic q
);
    logic m;                             // 第一级：可能停在半路上。除了第二级，谁也不许用它

`ifdef CDC_SIM
    // 仿真模型：时钟沿到来时，d 如果刚刚才变，采到旧值还是新值由 cdc_sim 抛硬币决定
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

    always_ff @(posedge clk) q <= m;     // 第二级：给第一级留出整整一个周期安定下来
endmodule
