// afifo 的参考答案：两个指针各留一份二进制给自己用，另存一份格雷码给对面看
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

    // ── 写的一边（wclk）──
    logic [AW:0] wbin, wbin_next, wgray;
    logic [AW:0] rgray_w;                // 同步过来的读指针，可能旧几个周期

    // 送给对面的必须直接来自触发器：先换成格雷码，再存一级
    assign wbin_next = wbin + (AW+1)'(push && !full);
    always_ff @(posedge wclk) begin
        if (wrst) begin
            wbin  <= '0;
            wgray <= '0;
        end else begin
            wbin  <= wbin_next;
            wgray <= wbin_next ^ (wbin_next >> 1);
        end
    end
    always_ff @(posedge wclk) begin
        if (push && !full) mem[wbin[AW-1:0]] <= wdata;
    end

    // 写指针正好多绕一圈就是满。二进制里是最高位不同、其余相同；
    // 换成格雷码，是最高两位都不同、其余相同
    assign full = (wgray == {~rgray_w[AW:AW-1], rgray_w[AW-2:0]});

    // ── 读的一边（rclk）──
    logic [AW:0] rbin, rbin_next, rgray;
    logic [AW:0] wgray_r, wbin_r;        // 同步过来的写指针，和它换回二进制的样子

    assign rbin_next = rbin + (AW+1)'(pop && !empty);
    always_ff @(posedge rclk) begin
        if (rrst) begin
            rbin  <= '0;
            rgray <= '0;
        end else begin
            rbin  <= rbin_next;
            rgray <= rbin_next ^ (rbin_next >> 1);
        end
    end

    assign empty  = (rgray == wgray_r);
    assign rcount = wbin_r - rbin;

    // 能读到的单元，写指针都早就走过去了，数据已经稳定，所以不必过同步器
    assign rdata = mem[rbin[AW-1:0]];

    // ── 两个指针各自过同步器，一位一个 ──
    for (genvar i = 0; i <= AW; i++) begin : g_sync
        sync2 u_r2w (.clk(wclk), .d(rgray[i]), .q(rgray_w[i]));
        sync2 u_w2r (.clk(rclk), .d(wgray[i]), .q(wgray_r[i]));
        // 格雷码换回二进制：从最高位一直异或到这一位
        assign wbin_r[i] = ^(wgray_r >> i);
    end
endmodule
