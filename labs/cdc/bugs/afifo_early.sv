// 和 afifo.sv 只差一处：为了让写存储器的路径短一点，写地址和数据先存一级，下一个 wclk 周期才写进 mem
module afifo #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             wclk,
    input  logic             wrst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    input  logic             rclk,
    input  logic             rrst,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data,
    output logic [AW:0]      out_count
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW:0]      wbin, wgray, rbin, rgray;
    logic [AW:0]      rgray_w;
    logic [AW:0]      wgray_r, wbin_r;
    logic             full, empty, push, pop;

    // ── 写入端（wclk 域）──
    assign in_ready = !full;
    assign push     = in_valid && in_ready;

    gray_cnt #(.W(AW + 1)) u_wptr (.clk(wclk), .rst(wrst), .inc(push), .bin(wbin), .gray(wgray));

    logic             push_q;
    logic [AW-1:0]    addr_q;
    logic [WIDTH-1:0] data_q;
    always_ff @(posedge wclk) begin
        push_q <= push && !wrst;
        addr_q <= wbin[AW-1:0];
        data_q <= in_data;
        if (push_q) mem[addr_q] <= data_q;
    end

    for (genvar i = 0; i <= AW; i++) begin : g_r2w
        sync2 u (.clk(wclk), .d(rgray[i]), .q(rgray_w[i]));
    end
    assign full = (wgray == {~rgray_w[AW:AW-1], rgray_w[AW-2:0]});

    // ── 读出端（rclk 域）──
    assign out_valid = !empty;
    assign pop       = out_valid && out_ready;

    gray_cnt #(.W(AW + 1)) u_rptr (.clk(rclk), .rst(rrst), .inc(pop), .bin(rbin), .gray(rgray));

    for (genvar i = 0; i <= AW; i++) begin : g_w2r
        sync2 u (.clk(rclk), .d(wgray[i]), .q(wgray_r[i]));
        assign wbin_r[i] = ^(wgray_r >> i);
    end
    assign empty     = (rgray == wgray_r);
    assign out_count = wbin_r - rbin;
    assign out_data  = mem[rbin[AW-1:0]];

    logic unused;
    assign unused = &{1'b0, wbin[AW]};
endmodule
