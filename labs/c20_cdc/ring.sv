// 用来看“复位什么时候松开”有多要紧的小电路：8 位环形计数器。
`ifdef CDC_SIM
`timescale 1ns/1ps
`endif

// 一只带异步复位的触发器。RST_VAL 是复位时的值。
module dffr #(
    parameter bit RST_VAL = 1'b0
) (
    input  logic clk,
    input  logic rst_n,
    input  logic d,
    output logic q
);
`ifdef CDC_SIM
    // 仿真用的模型：复位如果是在时钟沿之前很近的地方才松开的，
    // 这只触发器这一拍算已经出了复位、还是算仍在复位里，由 cdc_sim::late 抛硬币决定
    realtime t_rel = 0;
    always @(posedge rst_n) t_rel = $realtime;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n)                                  q <= RST_VAL;
        else if (cdc_sim::late($realtime - t_rel))   q <= RST_VAL;
        else                                         q <= d;
    end
`else
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) q <= RST_VAL;
        else        q <= d;
    end
`endif
endmodule

// 环形计数器（独热码）：复位后只有第 0 位是 1，以后每拍向高位挪一格，永远只有一位是 1。
// SYNC = 0：外面的复位直接接到每只触发器；SYNC = 1：先过复位同步器。
module ring #(
    parameter bit SYNC = 1'b0
) (
    input  logic       clk,
    input  logic       arst_n,
    output logic [7:0] q
);
    logic rst_n;

    if (SYNC) begin : g_sync
        rst_sync u_rs (.clk(clk), .arst_n(arst_n), .rst_n(rst_n));
    end else begin : g_raw
        assign rst_n = arst_n;
    end

    for (genvar i = 0; i < 8; i++) begin : g_ff
        dffr #(.RST_VAL(i == 0)) u (.clk(clk), .rst_n(rst_n), .d(q[(i + 7) % 8]), .q(q[i]));
    end
endmodule
