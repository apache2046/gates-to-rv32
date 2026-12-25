// 给证明用的外壳，办法和上一章相同：任选一个字，盯住它的地址 fa。
// 不同的是它的内容会变，所以记两份：
//   spec   没有 cache 的话，内存里现在应当是什么（每做完一次写就改）
//   inmem  真正的内存里是什么（只有写回才会改）
// 要证的是：每次读 fa，拿到的都是 spec。
module dcache_fv #(
    parameter int LINES = 4,
    parameter int WORDS = 2
) (
    input logic        clk, rst, req, we,
    input logic [31:2] addr,
    input logic [3:0]  wstrb,
    input logic [31:0] wdata,
    input logic        mem_ack, mem_rvalid, mem_wready,
    input logic [31:0] mem_rdata,
    input logic [31:2] fa                               // 盯住哪个字：求解器任选，选好就不许再变
);
    logic        ready, valid, mem_req, mem_we, mem_wvalid, miss, writeback;
    logic [31:0] rdata, mem_addr, mem_wdata;
    dcache_wb #(.LINES(LINES), .WORDS(WORDS)) dut (.*);

    // ───────────── 环境 ─────────────
    localparam int OW = $clog2(WORDS);
    logic          first = 1'b1;
    logic          waiting, want_we;                    // 收下了一次访问，还没有做完
    logic [31:2]   want;
    logic [3:0]    want_strb;
    logic [31:0]   want_data;
    logic          busy, writing;                       // 存储器正在搬一行，是写还是读
    logic [31:2]   line;
    logic [OW-1:0] beat;
    logic [31:0]   spec, inmem;
    logic          here;                                // 总线上正在过的就是 fa
    assign here = line + 30'(beat) == fa;

    always @(posedge clk) begin
        first <= 1'b0;
        if (rst) begin
            waiting <= 1'b0;
            busy    <= 1'b0;
            spec    <= inmem;                           // 复位把 cache 清空，没写回的就没了
        end else begin
            if (valid) begin
                waiting <= 1'b0;
                if (want_we && want == fa)
                    for (int i = 0; i < 4; i++) if (want_strb[i]) spec[8*i +: 8] <= want_data[8*i +: 8];
            end
            if (req && ready) begin
                waiting <= 1'b1;
                {want, want_we, want_strb, want_data} <= {addr, we, wstrb, wdata};
            end
            if (mem_req && mem_ack) begin
                busy    <= 1'b1;
                writing <= mem_we;
                line    <= mem_addr[31:2];
                beat    <= '0;
            end
            if (busy && (writing ? mem_wvalid && mem_wready : mem_rvalid)) begin
                if (writing && here) inmem <= mem_wdata;
                beat <= beat + 1'b1;
                if (beat == '1) busy <= 1'b0;
            end
        end
    end
    logic [31:2] fa_q;
    always @(posedge clk) fa_q <= fa;
    always @* begin
        if (first) assume (rst);
        else       assume (fa == fa_q);
        assume (!mem_ack || mem_req);
        assume (!mem_rvalid || (busy && !writing));
        if (mem_rvalid && here) assume (mem_rdata == inmem);    // 存储器记得最后写进去的
    end

    // 盯着的字该放在哪里：地址照 cache 的办法拆成三段
    localparam int IW = $clog2(LINES);
    localparam int TW = 32 - 2 - OW - IW;
    logic [TW-1:0] ft;
    logic [IW-1:0] fi;
    logic [OW-1:0] fw;
    assign {ft, fi, fw} = fa;

    // ───────────── 从外面看得见的 ─────────────
    always @(posedge clk) if (!first && !rst) begin
        if (valid && !want_we && want == fa) a_data: assert (rdata == spec);
        a_asked: assert (!valid || waiting);
        a_one:   assert (!(req && ready) || !waiting || valid);
        a_align: assert (!mem_req || mem_addr[2 + OW - 1:0] == '0);
        a_quiet: assert (!mem_req || !busy);
        a_wdata: assert (!mem_wvalid || (busy && writing));     // 没有写请求，不许送数据
        c_back:  cover (valid && !want_we && want == fa && inmem == 32'h1234_5678 && rdata == 32'h1234_5678 && !dut.dirtys[fi]);
        c_wrote: cover (busy && writing && here && mem_wvalid && mem_wready && mem_wdata == 32'h1234_5678 && inmem == '0);
        c_late:  cover (dut.valids[fi] && dut.dirtys[fi] && dut.tags[fi] == ft && inmem != spec);
    end

    // ───────────── 不变式 ─────────────
    localparam logic [2:0] LOOKUP = 3'd0, WB_ASK = 3'd1, WB_DATA = 3'd2, REQUEST = 3'd3, FILL = 3'd4, REPLAY = 3'd5;
    logic holding, mine;
    assign holding = dut.valids[fi] && dut.tags[fi] == ft;      // fa 那一行在 cache 里
    assign mine    = dut.a_index == fi;                         // 手上的这次访问用的是同一格
    always @(posedge clk) if (!first && !rst) begin
        // 在 cache 里，那一格就是对的。正在被新的一行覆盖时不算
        if (holding && !(mine && dut.state == FILL)) i_kept: assert (dut.data[{fi, fw}] == spec);
        // 内存什么时候可以是旧的？只有一种情形：那一行在 cache 里，是 dirty 的，而且还没有写回去
        if (!holding || !dut.dirtys[fi]
            || (mine && (dut.state == REQUEST || dut.state == FILL))
            || (mine && dut.state == WB_DATA && dut.beat > fw)) i_fresh: assert (inmem == spec);
        // 正在取的就是 fa 那一行：已经填过去的格子是对的
        if (mine && dut.state == FILL && dut.a_tag == ft && dut.beat > fw)
            i_filled: assert (dut.data[{fi, fw}] == spec);

        // 下面几条把外壳和 cache 内部对上号
        i_look: assert (!(dut.look && dut.again) && (dut.state == LOOKUP || !(dut.look || dut.again)));
        if (dut.look) i_read: assert (dut.tag_q == dut.tags[dut.a_index] && dut.valid_q == dut.valids[dut.a_index]
                                      && (dut.a_we || dut.data_q == dut.data[dut.a[2 +: OW + IW]]));
        if (dut.state == WB_ASK || dut.state == WB_DATA)
            i_old: assert (dut.valids[dut.a_index] && dut.old_tag == dut.tags[dut.a_index]);
        if (dut.state == WB_DATA) i_send: assert (dut.data_q == dut.data[{dut.a_index, dut.beat}]);
        if (dut.state == WB_ASK || dut.state == REQUEST) i_beat: assert (dut.beat == '0);
        if (dut.state == WB_ASK || dut.state == WB_DATA || dut.state == REQUEST || dut.state == FILL)
            i_miss: assert (!(dut.valids[dut.a_index] && dut.tags[dut.a_index] == dut.a_tag));
        i_state: assert (dut.state <= REPLAY);
        i_wait: assert (waiting == (dut.look || dut.again || dut.state != LOOKUP));
        i_want: assert (!waiting || {want, want_we, want_strb, want_data} == {dut.a, dut.a_we, dut.a_strb, dut.a_wdata});
        i_busy: assert (busy == (dut.state == FILL || dut.state == WB_DATA));
        i_line: assert (!busy || (writing == (dut.state == WB_DATA) && beat == dut.beat
                                  && line == {writing ? dut.old_tag : dut.a_tag, dut.a_index, OW'(0)}));
    end
endmodule
