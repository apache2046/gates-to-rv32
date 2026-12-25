// 练习 afifo 的一份错误答案，用来检验测试台：make ex-afifo DUT=bugs/afifo__full.sv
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
    logic [AW:0]  wbin, wnext, wgray, rgray_w, rbin, rnext, rgray, wgray_r, wbin_r;

    assign wnext = wbin + (AW+1)'(push && !full);
    assign rnext = rbin + (AW+1)'(pop && !empty);
    always_ff @(posedge wclk) begin
        if (wrst) begin
            wbin  <= '0;
            wgray <= '0;
        end else begin
            wbin  <= wnext;
            wgray <= wnext ^ (wnext >> 1);
        end
    end
    always_ff @(posedge rclk) begin
        if (rrst) begin
            rbin  <= '0;
            rgray <= '0;
        end else begin
            rbin  <= rnext;
            rgray <= rnext ^ (rnext >> 1);
        end
    end
    always_ff @(posedge wclk) if (push && !full) mem[wbin[AW-1:0]] <= wdata;

    for (genvar i = 0; i <= AW; i++) begin : g_sync
        sync2 u_r2w (.clk(wclk), .d(rgray[i]), .q(rgray_w[i]));
        sync2 u_w2r (.clk(rclk), .d(wgray[i]), .q(wgray_r[i]));
        assign wbin_r[i] = ^(wgray_r >> i);
    end
    assign full   = (wgray == {~rgray_w[AW], rgray_w[AW-1:0]});
    assign empty  = (rgray == wgray_r);
    assign rcount = wbin_r - rbin;
    assign rdata  = mem[rbin[AW-1:0]];
endmodule
