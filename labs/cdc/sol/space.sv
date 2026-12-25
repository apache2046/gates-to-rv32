// 练习 space 的参考答案
module space #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             wclk,
    input  logic             wrst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    output logic [AW:0]      in_space,
    input  logic             rclk,
    input  logic             rrst,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW:0]      wbin, wgray, rbin, rgray;
    logic [AW:0]      rgray_w, wgray_r;
    logic             push, pop;

    // ── wclk 域 ──
    assign in_ready = (wgray != {~rgray_w[AW:AW-1], rgray_w[AW-2:0]});
    assign push     = in_valid && in_ready;
    gray_cnt #(.W(AW + 1)) u_wptr (.clk(wclk), .rst(wrst), .inc(push), .bin(wbin), .gray(wgray));
    always_ff @(posedge wclk) if (push) mem[wbin[AW-1:0]] <= in_data;

    // ── rclk 域 ──
    assign out_valid = (rgray != wgray_r);
    assign pop       = out_valid && out_ready;
    gray_cnt #(.W(AW + 1)) u_rptr (.clk(rclk), .rst(rrst), .inc(pop), .bin(rbin), .gray(rgray));
    assign out_data = mem[rbin[AW-1:0]];

    for (genvar i = 0; i <= AW; i++) begin : g_sync
        sync2 u_r2w (.clk(wclk), .d(rgray[i]), .q(rgray_w[i]));
        sync2 u_w2r (.clk(rclk), .d(wgray[i]), .q(wgray_r[i]));
    end

    // 看到的读指针是旧的，只会比真的小；所以“存着几个”只会多算，“还能写几个”只会少报
    logic [AW:0] rbin_w;
    for (genvar i = 0; i <= AW; i++) begin : g_g2b
        assign rbin_w[i] = ^(rgray_w >> i);
    end
    assign in_space = (AW+1)'(DEPTH) - (wbin - rbin_w);

    logic unused;
    assign unused = &{1'b0, rbin[AW]};
endmodule
