// 证明两个核看到的内存是同一份。任选一个字 fa，记下全系统里它现在应当是什么（spec）：
// 不管哪个核、什么时候读它，读到的都必须是 spec。
`ifndef MESI
`define MESI 0
`endif
module coherence_fv #(
    parameter int AW    = 4,
    parameter int LINES = 2,
    parameter int WORDS = 2
) (
    input logic               clk, rst,
    input logic [1:0]         req, we,
    input logic [1:0][AW-1:0] addr,
    input logic [1:0][31:0]   wdata,
    input logic [AW-1:0]      fa                        // 盯住哪个字：求解器任选，选好就不许再变
);
    localparam int OW = $clog2(WORDS), IW = $clog2(LINES), LA = AW - OW, TW = LA - IW;
    localparam logic [1:0] I = 2'd0, E = 2'd2, M = 2'd3;
    logic [1:0]       ready, bus_kind;
    logic [1:0][31:0] rdata;
    logic             bus_busy, bus_who;
    logic [LA-1:0]    bus_line;
    two_cores #(.AW(AW), .LINES(LINES), .WORDS(WORDS), .MESI(1'(`MESI))) dut (.*);

    logic               first = 1'b1;
    logic [AW-1:0]      fa_q;
    logic [1:0]         req_q, we_q;                    // 上个周期没有做完的请求，这个周期要原样留着
    logic [1:0][AW-1:0] addr_q;
    logic [1:0][31:0]   wdata_q;
    logic [31:0]        spec;
    logic [1:0][3:0]    late;                           // 等了几个周期
    logic [TW-1:0] ft;
    logic [IW-1:0] fi;
    logic [OW-1:0] fw;
    assign {ft, fi, fw} = fa;
    logic [31:0] inmem;
    assign inmem = dut.mem[{ft, fi}][32 * fw +: 32];

    always @(posedge clk) begin
        first <= 1'b0;
        fa_q  <= fa;
        req_q <= rst ? 2'b00 : req & ~ready;
        {we_q, addr_q, wdata_q} <= {we, addr, wdata};
        for (int k = 0; k < 2; k++) begin
            late[k] <= (rst || !req[k] || ready[k]) ? 4'd0 : late[k] + 4'd1;
            if (req[k] && ready[k] && we[k] && addr[k] == fa) spec <= wdata[k];
        end
        if (rst) spec <= inmem;                         // 复位清空了 cache，剩下的就是内存里的
    end
    always @* begin
        if (first) assume (rst);
        else       assume (fa == fa_q);
        if (rst)   assume (req == 2'b00);
        for (int k = 0; k < 2; k++)
            if (!first && req_q[k]) assume (rst || (req[k] && we[k] == we_q[k] && addr[k] == addr_q[k] && wdata[k] == wdata_q[k]));
    end

    // 盯着的那一行，两个 cache 里各是什么状态、什么内容
    logic [1:0][1:0]  st;
    logic [1:0][31:0] copy;
    for (genvar k = 0; k < 2; k++) begin : g_see
        assign st[k]   = dut.g_core[k].c.tag[fi] == ft ? dut.g_core[k].c.state[fi] : I;
        assign copy[k] = dut.g_core[k].c.data[fi][32 * fw +: 32];
        always @(posedge clk) if (!first && !rst) begin
            if (req[k] && ready[k] && !we[k] && addr[k] == fa) a_value: assert (rdata[k] == spec);
            a_soon: assert (late[k] <= 4'd3);           // 最多等 3 个周期：对方一次，自己写回一次，对方再一次
            i_copy: assert (st[k] == I || copy[k] == spec);     // 不变式：谁手里有，谁手里的就是新的
        end
    end

    always @(posedge clk) if (!first && !rst) begin
        // 两个核写同一个字，总有先后，不会在同一个周期做完
        a_order: assert (!(req == 2'b11 && ready == 2'b11 && we == 2'b11 && addr[0] == fa && addr[1] == fa));
        // 不变式：一边是 M 或 E，另一边就没有；没有人是 M，内存里的就是新的
        i_alone: assert (!((st[0] == M || st[0] == E) && st[1] != I) && !((st[1] == M || st[1] == E) && st[0] != I));
        i_mem:   assert (st[0] == M || st[1] == M || inmem == spec);
        // ── 要查的情形真的走得到 ──
        c_give:  cover (bus_busy && bus_kind == 2'd0 && bus_line == {ft, fi} && st[~bus_who] == M);          // 新的在别人手里
        c_both:  cover (st[0] == 2'd1 && st[1] == 2'd1 && spec == 32'h1234_5678 && req == 2'b11);
        c_late:  cover (late[0] == 4'd3);
    end
endmodule
