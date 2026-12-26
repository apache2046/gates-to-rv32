// qspi_mem 的形式验证。主设备只要守 mbus 的规矩，不管它什么时候来、等多久、要什么，下面这些一定成立：
//   rule   从设备这一边的每条总线规矩都守住了（soc/rtl/mbus_rules.sv）
//   one    两片存储器从不同时被选中
//   short  PSRAM 的片选一次最多低 LIMIT 个周期。8 个字的时候 LIMIT = 79，12.5 MHz 是 6.32 微秒，离 8 微秒还有余量
//   rest   PSRAM 的片选升上去以后，至少高两个周期才会再落下来
//   tail   最后一个 SCK 之后，片选至少再低一个周期
//   fight  对方可能在送数据的时候，我们一根线也不推；片选升上去之后还要再空一个周期
// 仿真里的主设备磨蹭几个周期就继续了，求解器可以让它磨蹭到天荒地老。复位随时可以来，但是每次至少两个周期。
module qspi_fv #(
    parameter int CHUNK = 8
) (
    input logic                       clk,
    input logic                       rst,
    input logic [mbus_pkg::REQ_W-1:0] req_i,
    input logic [3:0]                 io_i
);
    localparam int CW = $clog2(CHUNK);
    localparam logic [3:0] WAIT = 4'd0, IDLE = 4'd1, CMD = 4'd2, HEAD = 4'd3, DUMMY = 4'd4, READ = 4'd5, TAKE = 4'd6, SKIP = 4'd7, WRITE = 4'd8,
                           RAW = 4'd9, DRAIN = 4'd10, GAP = 4'd11;         // 和 qspi_mem.sv 里 enum 的次序一致
    mbus_pkg::req_t req;
    mbus_pkg::rsp_t rsp;
    logic [3:0]     m_bad;
    logic [4:0]     s_bad;
    logic           sck;
    logic [1:0]     cs_n;
    logic [3:0]     io_o, io_oe;
    assign req = req_i;
    qspi_mem #(.POWERUP(32), .CHUNK(CHUNK)) dut (.*);
    mbus_rules rm (.*);

    // ── 复位 ── 一开始至少三个周期；以后每次至少两个
    logic [1:0] age = 2'd0;
    logic       rst_was = 1'b0, rst_was2 = 1'b0, on;
    always_ff @(posedge clk) begin
        if (age != 2'd3) age <= age + 2'd1;
        rst_was  <= rst;
        rst_was2 <= rst_was;
    end
    always @(posedge clk) begin
        if (age != 2'd3)            assume (rst);
        if (rst_was && !rst_was2)   assume (rst);
    end
    assign on = (age == 2'd3);

    // ── 从引脚上数出来的 ──
    localparam int LIMIT = 8 + 6 + 8 * CHUNK + 1;
    logic [9:0] low;                                     // PSRAM 的片选已经低了几个周期
    logic [1:0] high;                                    // 它已经高了几个周期，数到 3 为止
    logic       theirs;                                  // 这一次选中期间，对方可能已经在送数据
    logic [1:0] was;
    logic       run_was;
    always_ff @(posedge clk) begin
        was     <= cs_n;
        run_was <= dut.run;
        low     <= cs_n[1] ? 10'd0 : low + 10'd1;
        high    <= !cs_n[1] ? 2'd0 : (high == 2'd3) ? 2'd3 : high + 2'd1;
        theirs  <= (cs_n != 2'b11) && (theirs || dut.state == READ);
    end

    always @(posedge clk) if (on) begin
        one:   assert (cs_n != 2'b00);
        short: assert (low <= LIMIT);
        rest:  assert (!(!cs_n[1] && was[1]) || high >= 2'd2);
        tail:  assert (!(cs_n == 2'b11 && was != 2'b11) || !run_was);
        fight: assert (!theirs || io_oe == 4'd0);
        if (!rst) begin
            env:  assume (m_bad == 4'd0);
            rule: assert (s_bad == 5'd0);
            c_read:  cover (rsp.r_valid && rsp.r_last && !rm.is_write && rm.len == 8'd1 && dut.ram);
            c_write: cover (rsp.r_valid && rm.is_write && rm.len == 8'd1 && !rsp.r_err && dut.ram);
        end
    end

`ifdef INVARIANTS
    // ── 归纳证明用的不变式：DUT 里的状态，和总线规矩、引脚计数之间的关系 ──
    logic [3:0]  s;
    logic [2:0]  c;
    logic        rd, wt;                                 // 正在做一次读；一次写
    logic [8:0]  given;                                  // 已经摆出来的响应：取走的加上手里的
    logic [CW-1:0] word;                                 // 正在线上的是这一段里的第几个字
    assign s     = dut.state;
    assign c     = dut.c;
    assign rd    = rm.busy && !rm.is_write;
    assign wt    = rm.busy && rm.is_write;
    assign given = rm.r_cnt + 9'(dut.r_valid);
    assign word  = dut.at[2 +: CW] + CW'(dut.done);
    always @(posedge clk) if (on) begin
        r_first: assert (!(rst && rst_was && !rst_was2)                                   // 复位的第二个周期
                         || (s == WAIT && !dut.run && !dut.open && dut.at == '0 && low <= LIMIT));
        r_low:   assert (!rst_was || dut.boot);
    end
    // 复位的第一个沿过后，片选还要多低一个周期，那个周期里下面这些不成立
    always @(posedge clk) if (on && !(rst && rst_was)) begin
        // ── 片选和状态 ──
        p_open: assert (!(dut.open || dut.raw) || !dut.ram);
        p_raw:  assert (s != RAW || dut.raw);
        p_cmd:  assert (s != CMD || dut.boot || !dut.ram);                                // PSRAM 早就在 QPI 模式里，平时不用一位一位地送命令
        p_run:  assert (!dut.run || cs_n == {!dut.ram, dut.ram});                         // 有时钟的周期，选中的一定是该选的那片
        p_flash: assert (dut.ram || cs_n[1]);
        p_wait: assert (s != WAIT || (cs_n == 2'b11 && !dut.run && (high >= 2'd1 || dut.at <= 22'd1)));
        p_calm: assert (!(s inside {IDLE, TAKE, SKIP, DRAIN}) || (cs_n[1] && high >= 2'd1 && !dut.run));
        p_first: assert (!((s inside {CMD, RAW} || (s == HEAD && dut.ram)) && c == 3'd0) || (cs_n[1] && high >= 2'd1 && !dut.run));
        p_calm2: assert (s != SKIP || cs_n == 2'b11);
        p_idle: assert (s != IDLE || dut.open || cs_n == 2'b11);
        p_only: assert (!dut.open || s inside {IDLE, READ, TAKE, RAW, GAP});              // flash 没有放开，只可能在做这几样
        p_open2: assert (!(dut.open && s == GAP) || !dut.more || dut.raw || dut.done);    // 有一个例外：最后一个字还在收
        p_first2: assert (!((s == CMD || (s == HEAD && dut.ram)) && c == 3'd0) || cs_n == 2'b11);
        p_on:   assert (!(s inside {DUMMY, WRITE} || (s == HEAD && !dut.ram) || (s inside {CMD, HEAD, RAW} && c != 3'd0))
                        || (dut.run && cs_n == {!dut.ram, dut.ram}));
        p_read: assert (s != READ || cs_n == {!dut.ram, dut.ram});
        // ── PSRAM 的片选低了多久 ──
        if (dut.ram) begin
            l_head:  assert (!(s inside {CMD, HEAD}) || low == (c == 3'd0 ? 10'd0 : 10'(c) - 10'd1));
            l_dummy: assert (s != DUMMY || (low == 10'd7 + 10'(c) && c <= 3'd5));
            l_read:  assert (s != READ || low <= 10'd13 + 10'(c) + 10'(word) * 10'd8);
            l_write: assert (s != WRITE || low <= 10'd7 + 10'(c) + (dut.full ? 10'(word) * 10'd8 : 10'd0));
            l_gap:   assert (s != GAP || cs_n[1] || low <= LIMIT - 1 - 10'(dut.run));
        end
        l_part:  assert (s != WRITE || dut.full || c <= 3'd1);
        // ── 谁在推线 ──
        f_drive: assert (!(theirs && s inside {CMD, HEAD, WRITE, RAW}) || (cs_n == 2'b11 && c == 3'd0));
        f_raw:   assert (!(dut.raw && dut.open) || !theirs);
        f_read:  assert (!(s inside {DUMMY, READ}) || c == 3'd0 || io_oe == 4'd0);
        f_seq:   assert (s != READ || !(theirs || c != 3'd0) || io_oe == 4'd0);
        if (!rst) begin
            // ── 总线 ──
            i_code: assert (s <= GAP);
            i_boot: assert (!dut.boot || (!rm.busy && !dut.r_valid && !dut.open && !dut.cap && !dut.done && s inside {WAIT, CMD, HEAD, GAP}
                                          && dut.step <= 3'd4 && dut.ram == (dut.step != 3'd0) && (s != HEAD || (dut.step == 3'd1 && c <= 3'd1))));
            i_new:  assert (!dut.boot || (!dut.raw && !dut.wr && !dut.more && dut.mask == 4'd0));
            i_wait: assert (s != WAIT || dut.boot);
            // 没有访问的时候在 IDLE；或者最后一个响应刚刚取走，还在 GAP 里等片选升上去
            i_idle: assert (dut.boot || (rm.busy ? s != IDLE : (s == IDLE || (s == GAP && !dut.more && !dut.r_valid && !dut.cap && !dut.done))));
            i_free: assert (rm.busy || (rm.w_cnt == 9'd0 && rm.r_cnt == 9'd0 && !rm.w_all));
            i_rest: assert (s != IDLE || (!dut.r_valid && !dut.cap && !dut.done));
            i_done: assert (!dut.done || (dut.cap && !dut.r_valid && !dut.raw && rd && dut.more && s inside {READ, GAP} && (s != READ || c == 3'd0)));
            if (rm.busy) i_dir:  assert (dut.wr == rm.is_write && !dut.boot);
            if (rm.busy) i_owes: assert (dut.more || dut.r_valid);                       // 还没有答完，或者答案正举着等人取
            if (rd) begin
                i_r1: assert (s inside {CMD, HEAD, DUMMY, READ, GAP} && (!dut.raw || s == GAP));
                i_r2: assert (rm.r_cnt <= {1'b0, rm.len} && dut.more == (given <= {1'b0, rm.len}));
                i_r3: assert (!dut.more || {1'b0, dut.left} == {1'b0, rm.len} - given);
                i_r4: assert (!dut.r_valid || dut.r_last == !dut.more);
                i_r5: assert (dut.more || s == GAP);
                i_r6: assert (!dut.r_err);
                i_r7: assert (!(s inside {CMD, HEAD, DUMMY}) || !dut.r_valid);
                i_r8: assert (s != READ || c == 3'd0 || dut.left != 8'd0 || !dut.done);
            end
            if (wt) begin
                i_w1: assert (s inside {TAKE, SKIP, HEAD, WRITE, RAW, DRAIN, GAP} && (dut.ram || dut.raw || s inside {DRAIN, GAP}));
                i_w2: assert (!(s inside {TAKE, DRAIN}) || (!rm.w_all && !dut.r_valid && dut.more));
                i_w3: assert (!(s inside {SKIP, HEAD, WRITE, RAW, GAP}) || rm.w_all == dut.last);
                i_w4: assert (rm.r_cnt == 9'd0 && dut.more == !dut.r_valid);
                i_w5: assert (dut.more || (s == GAP && rm.w_all));
                i_w6: assert (!dut.r_valid || (dut.r_last && s == GAP));
                i_w7: assert (!(s inside {SKIP, HEAD, WRITE}) || dut.ram);
                i_w8: assert (s != GAP || dut.ram || dut.mask == 4'd0);
                i_w9: assert (s != DRAIN || (!dut.ram && !dut.raw));
                i_wa: assert (s != GAP || dut.ram || dut.raw || dut.last);                // 写 flash：数据全扔掉了才会到这里
            end
            i_hold: assert (!rm.r_wait || (dut.r_valid && (rm.is_write || rm.r_was == rm.r_now)));
        end
    end
`endif
endmodule
