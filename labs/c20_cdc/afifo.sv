// 异步 FIFO：写入端用 wclk，读出端用 rclk，两个时钟没有任何关系。
// 和第 7 章的同步 FIFO 一样是“一块存储 + 两个指针”，不同的只有一处：
// 每一边要知道对面的指针走到哪了，而对面的指针是另一个时钟域的。办法是把指针换成 Gray 码再过同步器。
// DEPTH 必须是 2 的幂，且不小于 4。复位时两边都要保持几拍，让同步器里的旧值流干净。
module afifo #(
    parameter int  WIDTH = 8,
    parameter int  DEPTH = 8,
    localparam int AW    = $clog2(DEPTH)
) (
    // 写入端
    input  logic             wclk,
    input  logic             wrst,
    input  logic             in_valid,
    output logic             in_ready,
    input  logic [WIDTH-1:0] in_data,
    // 读出端
    input  logic             rclk,
    input  logic             rrst,
    output logic             out_valid,
    input  logic             out_ready,
    output logic [WIDTH-1:0] out_data,
    output logic [AW:0]      out_count              // 现在能读几个。可能比实际存着的少，绝不会多
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW:0]      wbin, wgray, rbin, rgray;     // 比地址多一位，和第 7 章一样
    logic [AW:0]      rgray_w;                      // 读指针，同步到 wclk 域
    logic [AW:0]      wgray_r, wbin_r;              // 写指针，同步到 rclk 域（Gray 码，和变回二进制之后的）
    logic             full, empty, push, pop;

    // ── 写入端（wclk 域）──
    assign in_ready = !full;
    assign push     = in_valid && in_ready;

    gray_cnt #(.W(AW + 1)) u_wptr (.clk(wclk), .rst(wrst), .inc(push), .bin(wbin), .gray(wgray));

    always_ff @(posedge wclk) begin
        if (push) mem[wbin[AW-1:0]] <= in_data;
    end

    for (genvar i = 0; i <= AW; i++) begin : g_r2w
        sync2 u (.clk(wclk), .d(rgray[i]), .q(rgray_w[i]));
    end

    // 满：写指针比读指针正好多走了一圈。二进制里是“最高位不同、其余相同”，
    // 换成 Gray 码就是“最高两位都不同、其余相同”
    assign full = (wgray == {~rgray_w[AW:AW-1], rgray_w[AW-2:0]});

    // ── 读出端（rclk 域）──
    assign out_valid = !empty;
    assign pop       = out_valid && out_ready;

    gray_cnt #(.W(AW + 1)) u_rptr (.clk(rclk), .rst(rrst), .inc(pop), .bin(rbin), .gray(rgray));

    for (genvar i = 0; i <= AW; i++) begin : g_w2r
        sync2 u (.clk(rclk), .d(wgray[i]), .q(wgray_r[i]));
    end

    assign empty = (rgray == wgray_r);              // 空：两个指针相同

    // 能读几个 = 看到的写指针 − 读指针。Gray 码不能直接做减法，先变回二进制：
    // 第 i 位 = Gray 码从最高位到第 i 位全部异或起来
    for (genvar i = 0; i <= AW; i++) begin : g_g2b
        assign wbin_r[i] = ^(wgray_r >> i);
    end
    assign out_count = wbin_r - rbin;

    // 数据不过同步器：读指针指着的那个单元，是在写指针越过它之前写好的，
    // 而写指针要过两拍同步器才到这边。读到它的时候，它早就稳定了
    assign out_data = mem[rbin[AW-1:0]];

    logic unused;                                   // 写指针的最高位只在它的 Gray 码里用到
    assign unused = &{1'b0, wbin[AW]};
endmodule
