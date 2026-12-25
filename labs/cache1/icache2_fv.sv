// 两路组相联 cache 的证明。环境和要证的性质与 icache_fv.sv 完全相同，不变式对两路各写一遍。
// 那个字任选一个，盯住它：地址 fa，内容 fd。存储器每次送回它都是 fd，那么 cache 交出它的时候也必须是 fd。
// 对任选的一个字成立，就是对每一个字都成立。
module icache2_fv #(
    parameter int LINES = 4,
    parameter int WORDS = 2
) (
    input logic        clk, rst, req,
    input logic [31:2] addr,
    input logic        mem_ack, mem_rvalid,
    input logic [31:0] mem_rdata,
    input logic [31:2] fa,                              // 盯住哪个字、它的内容：求解器任选，选好就不许再变
    input logic [31:0] fd
);
    logic        ready, valid, mem_req, miss;
    logic [31:0] rdata, mem_addr;
    `DUT #(.LINES(LINES), .WORDS(WORDS)) dut (.*);

    // ───────────── 环境：一个守规矩的存储器，和一个随便取指的处理器 ─────────────
    localparam int OW = $clog2(WORDS);
    logic          first = 1'b1;
    logic          waiting;                             // 收下了一个地址，还没有给数据
    logic [31:2]   want;                                // 那个地址
    logic          busy;                                // 存储器正在送一行
    logic [31:2]   line;
    logic [OW-1:0] beat;                                // 下一个该送第几个字
    always @(posedge clk) begin
        first <= 1'b0;
        if (rst) begin
            waiting <= 1'b0;
            busy    <= 1'b0;
        end else begin
            if (valid) waiting <= 1'b0;
            if (req && ready) begin
                waiting <= 1'b1;
                want    <= addr;
            end
            if (mem_req && mem_ack) begin
                busy <= 1'b1;
                line <= mem_addr[31:2];
                beat <= '0;
            end
            if (busy && mem_rvalid) begin
                beat <= beat + 1'b1;
                if (beat == '1) busy <= 1'b0;
            end
        end
    end
    logic [31:2] fa_q;
    logic [31:0] fd_q;
    always @(posedge clk) {fa_q, fd_q} <= {fa, fd};
    always @* begin
        if (first) assume (rst);
        else       assume (fa == fa_q && fd == fd_q);
        assume (!mem_ack || mem_req);
        assume (!mem_rvalid || busy);
        if (busy && mem_rvalid && line + 30'(beat) == fa) assume (mem_rdata == fd);
    end

    localparam int IW = $clog2(LINES / 2);
    localparam int TW = 32 - 2 - OW - IW;
    logic [TW-1:0] ft;
    logic [IW-1:0] fi;
    logic [OW-1:0] fw;
    assign {ft, fi, fw} = fa;

    // ───────────── 要证的：和 icache_fv.sv 一样的五条 ─────────────
    always @(posedge clk) if (!first && !rst) begin
        if (valid && want == fa) a_data: assert (rdata == fd);
        a_asked: assert (!valid || waiting);
        a_one:   assert (!(req && ready) || !waiting || valid);
        a_align: assert (!mem_req || mem_addr[2 + OW - 1:0] == '0);
        a_quiet: assert (!mem_req || !busy);
    end

    // ───────────── 不变式：两路各一份 ─────────────
    localparam logic [1:0] LOOKUP = 2'd0, FILL = 2'd2;
    for (genvar w = 0; w < 2; w++) begin : g_inv
        logic filling;                                  // 正在往这一路的那一行里填东西
        assign filling = dut.state == FILL && dut.a_index == fi && dut.victim == 1'(w);
        always @(posedge clk) if (!first && !rst) begin
            if (dut.g_way[w].valids[fi] && dut.g_way[w].tags[fi] == ft && !filling)
                i_kept: assert (dut.g_way[w].data[{fi, fw}] == fd);
            if (filling && dut.a_tag == ft && dut.beat > fw)
                i_filled: assert (dut.g_way[w].data[{fi, fw}] == fd);
            if (dut.look) i_read: assert (dut.state == LOOKUP
                && dut.g_way[w].data_q == dut.g_way[w].data[dut.a[2 +: OW + IW]]
                && dut.g_way[w].tag_q == dut.g_way[w].tags[dut.a_index]
                && dut.g_way[w].valid_q == dut.g_way[w].valids[dut.a_index]);
        end
    end
    always @(posedge clk) if (!first && !rst) begin
        i_wait: assert (waiting == (dut.look || dut.state != LOOKUP));
        i_want: assert (!waiting || want == dut.a);
        i_busy: assert (busy == (dut.state == FILL));
        i_line: assert (!busy || (line == {dut.a_tag, dut.a_index, OW'(0)} && beat == dut.beat));
    end
endmodule
