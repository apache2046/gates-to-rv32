// 给证明用的外壳：处理器什么时候取、取哪里，存储器什么时候应答、除了一个字以外送什么，全由求解器随便选。
// 那个字任选一个，盯住它：地址 fa，内容 fd。存储器每次送回它都是 fd，那么 cache 交出它的时候也必须是 fd。
// 对任选的一个字成立，就是对每一个字都成立。
module icache_fv #(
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

    // 盯着的字该放在哪里：地址照 cache 的办法拆成三段
    localparam int IW = $clog2(LINES);
    localparam int TW = 32 - 2 - OW - IW;
    logic [TW-1:0] ft;
    logic [IW-1:0] fi;
    logic [OW-1:0] fw;
    assign {ft, fi, fw} = fa;

    // ───────────── 要证的：从外面看得见的五条 ─────────────
    always @(posedge clk) if (!first && !rst) begin
        if (valid && want == fa) a_data: assert (rdata == fd);
        a_asked: assert (!valid || waiting);            // 没有人在等，就不许给
        a_one:   assert (!(req && ready) || !waiting || valid);     // 上一个还没给，不许收下一个
        a_align: assert (!mem_req || mem_addr[2 + OW - 1:0] == '0);
        a_quiet: assert (!mem_req || !busy);            // 一行没送完，不许再要
        c_hit:   cover (valid && want == fa && rdata == 32'h1234_5678);
        c_evict: cover (miss && want == fa && dut.valids[fi]);      // 被挤出去过，又来取
    end

    // ───────────── 不变式：从里面看，盯着的字在 cache 里的时候一定是对的 ─────────────
    localparam logic [1:0] LOOKUP = 2'd0, FILL = 2'd2;  // 读入器不认别的模块里的枚举名，写成编号
    logic filling;                                      // 正在往那一行里填东西
    assign filling = dut.state == FILL && dut.a_index == fi;
    always @(posedge clk) if (!first && !rst) begin
        // 有效、tag 又对得上，那一格里就是 fd。正在换掉它的时候不算：tag 要到整行填完才换
        if (dut.valids[fi] && dut.tags[fi] == ft && !filling)
            i_kept: assert (dut.data[{fi, fw}] == fd);
        // 正在填的就是盯着的那一行：已经填过去的格子是对的
        if (filling && dut.a_tag == ft && dut.beat > fw)
            i_filled: assert (dut.data[{fi, fw}] == fd);
        // 在比较的那个周期，RAM 的输出正是 a 指的那一格
        if (dut.look) i_read: assert (dut.state == LOOKUP
                                      && dut.data_q == dut.data[dut.a[2 +: OW + IW]]
                                      && dut.tag_q == dut.tags[dut.a_index]
                                      && dut.valid_q == dut.valids[dut.a_index]);
        // 外壳和 cache 对“进行到哪一步”的看法一致
        i_wait: assert (waiting == (dut.look || dut.state != LOOKUP));
        i_want: assert (!waiting || want == dut.a);
        i_busy: assert (busy == (dut.state == FILL));
        i_line: assert (!busy || (line == {dut.a_tag, dut.a_index, OW'(0)} && beat == dut.beat));
    end
endmodule
