// 两种最普通的触发器，各带一段仿真用的模型。综合时它们就是一句 always_ff。
// 打开模型之后（make … META=1），输入或者复位要是在时钟沿之前很近的地方才变，这一只触发器自己抛一次硬币。
// 关键在“自己”两个字：同一根线接到两只触发器，一只可能采到新值，另一只可能还是旧值。
`ifdef CDC_SIM
`timescale 1ns/1ps
`endif

// 同步复位
module dffm #(
    parameter bit INIT = 1'b0               // 复位时的值
) (
    input  logic clk,
    input  logic rst,
    input  logic d,
    output logic q
);
`ifndef CDC_SIM
    always_ff @(posedge clk) q <= rst ? INIT : d;
`else
    logic    d_now, d_old;
    realtime t_d = 0;
    always @(d) begin
        d_old = d_now;
        d_now = d;
        t_d   = $realtime;
    end
    always_ff @(posedge clk) q <= rst ? INIT : cdc_sim::late($realtime - t_d) ? d_old : d;
`endif
endmodule

// 异步复位，低有效
module dffr #(
    parameter bit INIT = 1'b0
) (
    input  logic clk,
    input  logic rst_n,
    input  logic d,
    output logic q
);
`ifndef CDC_SIM
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) q <= INIT;
        else        q <= d;
    end
`else
    logic    d_now, d_old;
    realtime t_d = 0, t_rel = 0;
    always @(d) begin
        d_old = d_now;
        d_now = d;
        t_d   = $realtime;
    end
    always @(posedge rst_n) t_rel = $realtime;
    // 复位要是在时钟沿之前很近的地方才松开，这个沿算不算已经出了复位，抛硬币决定
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n)                                q <= INIT;
        else if (cdc_sim::late($realtime - t_rel)) q <= INIT;
        else                                       q <= cdc_sim::late($realtime - t_d) ? d_old : d;
    end
`endif
endmodule
