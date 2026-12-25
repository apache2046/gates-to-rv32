// 一块会按要求出毛病的存储器，只用来检验测试算法（不综合）。
// victim 是出毛病的格子，aggr 是影响它的那个格子；kind = 0 时是好的
module ram_bad #(
    parameter int AW = 3
) (
    input  logic          clk,
    input  logic          we,
    input  logic          re,
    input  logic [AW-1:0] addr,
    input  logic          wdata,
    output logic          rdata,
    input  logic [4:0]    kind,
    input  logic [AW-1:0] victim,
    input  logic [AW-1:0] aggr,
    input  logic          power_up,                  // 重新上电：里面变成 fill 指定的样子
    input  logic [1:0]    fill                       // {奇数格, 偶数格}
);
    localparam int N = 1 << AW;

    logic          mem [N];
    logic          was, flips;
    logic [AW-1:0] at;                               // 真正访问到的格子（译码器坏了就不等于 addr）

    assign at = (kind == 5'd13 && addr == victim) ? aggr : addr;       // 13：访问 victim，到的却是 aggr

    always_ff @(posedge clk) begin
        if (power_up) begin
            for (int i = 0; i < N; i++) mem[i] = fill[i % 2];
        end else if (we) begin
            was   = mem[at];
            flips = (at == aggr) && (was != wdata);                    // 邻居 aggr 正在翻转
            // ── 写进去 ──
            if      (kind == 5'd3 && at == victim && !was && wdata) mem[at] = 1'b0;      // 3：升不上去
            else if (kind == 5'd4 && at == victim && was && !wdata) mem[at] = 1'b1;      // 4：降不下来
            else                                                    mem[at] = wdata;
            if (kind == 5'd14 && addr == victim) mem[aggr] = wdata;    // 14：写 victim，aggr 也被写了
            // ── 邻居一翻转，victim 跟着变 ──
            if (flips && wdata) begin                                  // aggr 从 0 变成 1
                if (kind == 5'd5) mem[victim] = !mem[victim];
                if (kind == 5'd7) mem[victim] = 1'b0;
                if (kind == 5'd8) mem[victim] = 1'b1;
            end
            if (flips && !wdata) begin                                 // aggr 从 1 变成 0
                if (kind == 5'd6)  mem[victim] = !mem[victim];
                if (kind == 5'd9)  mem[victim] = 1'b0;
                if (kind == 5'd10) mem[victim] = 1'b1;
            end
        end
        // ── 不管写了什么，victim 都被按住 ──
        if (kind == 5'd1) mem[victim] = 1'b0;                          // 1、2：固定为 0、1
        if (kind == 5'd2) mem[victim] = 1'b1;
        if (kind == 5'd11 &&  mem[aggr]) mem[victim] = 1'b0;           // 11 – 16：aggr 是某个值时才按住
        if (kind == 5'd12 && !mem[aggr]) mem[victim] = 1'b1;
        if (kind == 5'd15 &&  mem[aggr]) mem[victim] = 1'b1;
        if (kind == 5'd16 && !mem[aggr]) mem[victim] = 1'b0;
        if (re) rdata <= mem[at];
    end
endmodule
