// 分支预测：一张 BTB 加两位饱和计数器，只管 8 字节块里的一个位置。一次取两条指令，所以处理器里例化两份。
// ENTRIES = 0 时没有表，永远猜“不跳”
module btb #(
    parameter int ENTRIES = 32                  // 多少项，2 的幂
) (
    input  logic        clk,
    input  logic        rst,
    // 取指时查：这个 8 字节块里、归我管的那条指令会不会跳，跳到哪里
    input  logic [31:0] block,
    output logic        take,
    output logic [31:0] target,
    // EX 段有了结果，回来更新
    input  logic        up_valid,
    input  logic [31:0] up_block,
    input  logic        up_taken,
    input  logic [31:0] up_target
);
    generate
        if (ENTRIES == 0) begin : g_none
            assign take   = 1'b0;
            assign target = 32'd0;
            logic unused;                                        // 没有表，这些输入就用不着
            assign unused = &{1'b0, clk, rst, block, up_valid, up_block, up_taken, up_target};
        end else begin : g_btb
            localparam int IW = $clog2(ENTRIES);

            logic [ENTRIES-1:0] valid;
            logic [28-IW:0]     tag [ENTRIES];                   // 块号里除去编号，剩下的高位
            logic [31:0]        tgt [ENTRIES];
            logic [1:0]         cnt [ENTRIES];                   // 2、3 猜跳，0、1 猜不跳

            // ── 查 ──
            logic [IW-1:0] idx;
            logic [1:0]    count;
            assign idx    = block[IW+2:3];
            assign count  = cnt[idx];
            assign take   = valid[idx] && tag[idx] == block[31:IW+3] && count >= 2'd2;
            assign target = tgt[idx];

            // ── 更新：跳了就记下目标，计数器加；没跳只减计数器 ──
            logic [IW-1:0] ui;
            logic          uhit;
            logic [1:0]    ucnt;
            assign ui   = up_block[IW+2:3];
            assign uhit = valid[ui] && tag[ui] == up_block[31:IW+3];
            assign ucnt = cnt[ui];

            always_ff @(posedge clk) begin
                if (rst)                       valid     <= '0;
                else if (up_valid && up_taken) valid[ui] <= 1'b1;
            end
            always_ff @(posedge clk) begin
                if (up_valid && up_taken) begin
                    tag[ui] <= up_block[31:IW+3];
                    tgt[ui] <= up_target;
                    cnt[ui] <= !uhit ? 2'd2 : (ucnt == 2'd3) ? 2'd3 : ucnt + 2'd1;
                end else if (up_valid && uhit) begin
                    cnt[ui] <= (ucnt == 2'd0) ? 2'd0 : ucnt - 2'd1;
                end
            end

            logic unused;
            assign unused = &{1'b0, block[2:0], up_block[2:0]};  // 块地址的最低三位恒为 0；up_block 的由外面看过了
        end
    endgenerate
endmodule
