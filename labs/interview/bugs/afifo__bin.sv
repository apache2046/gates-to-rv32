// 练习 afifo 的一份错误答案，用来检验测试台：make ex-afifo DUT=bugs/afifo__bin.sv
module afifo #(
    parameter int W     = 8,
    parameter int DEPTH = 8
) (
    input  logic                   wclk,
    input  logic                   wrst,
    input  logic                   push,
    input  logic [W-1:0]           wdata,
    output logic                   full,
    input  logic                   rclk,
    input  logic                   rrst,
    input  logic                   pop,
    output logic [W-1:0]           rdata,
    output logic                   empty,
    output logic [$clog2(DEPTH):0] rcount
);
    localparam int AW = $clog2(DEPTH);
    logic [W-1:0] mem [DEPTH];
    logic [AW:0]  wbin, rbin, rbin_w, wbin_r;

    always_ff @(posedge wclk) begin
        if (wrst)               wbin <= '0;
        else if (push && !full) wbin <= wbin + 1'b1;
    end
    always_ff @(posedge wclk) if (push && !full) mem[wbin[AW-1:0]] <= wdata;
    always_ff @(posedge rclk) begin
        if (rrst)               rbin <= '0;
        else if (pop && !empty) rbin <= rbin + 1'b1;
    end

    for (genvar i = 0; i <= AW; i++) begin : g_sync
        sync2 u_r2w (.clk(wclk), .d(rbin[i]), .q(rbin_w[i]));
        sync2 u_w2r (.clk(rclk), .d(wbin[i]), .q(wbin_r[i]));
    end
    assign full   = (wbin == {~rbin_w[AW], rbin_w[AW-1:0]});
    assign empty  = (rbin == wbin_r);
    assign rcount = wbin_r - rbin;
    assign rdata  = mem[rbin[AW-1:0]];
endmodule
