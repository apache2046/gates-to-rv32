// 两个会听总线的 cache、一条总线、一块内存。处理器不在里面，由测试台来扮演。
// 总线轮流给：两边都要，就给上次没轮到的那个。
module two_cores #(
    parameter int AW    = 8,
    parameter int LINES = 4,
    parameter int WORDS = 4,
    parameter bit MESI  = 1'b0,
    localparam int LA = AW - $clog2(WORDS),
    localparam int LB = 32 * WORDS
) (
    input  logic                clk,
    input  logic                rst,
    input  logic [1:0]          req,                    // 第 0 位是核 0，第 1 位是核 1
    input  logic [1:0]          we,
    input  logic [1:0][AW-1:0]  addr,
    input  logic [1:0][31:0]    wdata,
    output logic [1:0]          ready,
    output logic [1:0][31:0]    rdata,
    // 给统计和看波形用：总线这个周期在做什么
    output logic                bus_busy,
    output logic                bus_who,
    output logic [1:0]          bus_kind,
    output logic [LA-1:0]       bus_line
);
    localparam logic [1:0] WB = 2'd3;

    logic [1:0]         breq, bgnt, s_have, sdirty;
    logic [1:0][1:0]    bkind;
    logic [1:0][LA-1:0] bline;
    logic [1:0][LB-1:0] bwdata, sdata;
    logic [LB-1:0]      brdata;
    logic               last;                           // 上次轮到谁

    for (genvar k = 0; k < 2; k++) begin : g_core
        snoop_cache #(.AW(AW), .LINES(LINES), .WORDS(WORDS), .MESI(MESI)) c (
            .clk, .rst,
            .req (req[k]), .we (we[k]), .addr (addr[k]), .wdata (wdata[k]), .ready (ready[k]), .rdata (rdata[k]),
            .breq (breq[k]), .bkind (bkind[k]), .bline (bline[k]), .bwdata (bwdata[k]),
            .bgnt (bgnt[k]), .brdata, .bshared (s_have[1 - k]),
            .svalid (bgnt[1 - k]), .skind (bkind[1 - k]), .sline (bline[1 - k]),        // 听的是另一个
            .s_have (s_have[k]), .sdirty (sdirty[k]), .sdata (sdata[k])
        );
    end

    assign bgnt[0] = breq[0] && !(breq[1] && last == 1'b0);
    assign bgnt[1] = breq[1] && !(breq[0] && last == 1'b1);
    always_ff @(posedge clk)
        if (rst) last <= 1'b1;
        else if (bgnt != 2'b00) last <= bgnt[1];

    assign bus_busy = bgnt != 2'b00;
    assign bus_who  = bgnt[1];
    assign bus_kind = bkind[bus_who];
    assign bus_line = bline[bus_who];

    // 谁有新的，谁拿出来；都没有，才用内存里的
    logic [LB-1:0] mem [2 ** LA];
    assign brdata = sdirty[~bus_who] ? sdata[~bus_who] : mem[bus_line];
    always_ff @(posedge clk)
        if (bus_busy) begin
            if (bus_kind == WB)         mem[bus_line] <= bwdata[bus_who];
            else if (sdirty[~bus_who])  mem[bus_line] <= sdata[~bus_who];       // 拿出来的同时也写进内存
        end
endmodule
