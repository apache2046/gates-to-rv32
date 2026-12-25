// 指令 cache。组相联，每个周期查一个字；没有命中就用一次 burst 把整行取回来（refill）。
//
// 时间：F1 把地址送给 RAM，F2 拿到 tag 和数据、比较。没命中时 F2 原地不动，一遍遍重查同一个地址，
//       行取回来之后自然就命中了。取回来的字一到总线上就直接转给 F2（streaming），不等整行到齐。
// 不经过 cache 的取指（BYTES = 0，或者地址在设备区）走同一条路，只是一次只取一个字、不写进 RAM。
module icache #(
    parameter int BYTES      = 4096,                    // 0 = 没有 cache。这三个都是 2 的幂
    parameter int WAYS       = 2,
    parameter int LINE_BYTES = 16                       // 至少 8；至少要有 2 组
) (
    input  logic        clk,
    input  logic        rst,
    // 查：每个周期都用 f1_pc 读 RAM，结果对应下一个周期的 f2_pc
    /* verilator lint_off UNUSEDSIGNAL */               // 只用中间几位，高位由 f2_pc 去比较
    input  logic [31:2] f1_pc,
    /* verilator lint_on UNUSEDSIGNAL */
    input  logic        f2_valid,
    input  logic [31:2] f2_pc,
    input  logic        f2_room,                        // 队列里有空位：取回来的字一定收得下
    input  logic        nonspec,                        // 前面的指令全都做完了，这个地址不是猜的
    output logic        rsp_valid,
    output logic [31:0] rsp_data,
    output logic        rsp_err,
    // fence.i：全部作废
    input  logic        inval,                          // 一直为 1，直到 inval_done
    output logic        inval_done,
    // 总线（只读）
    output logic        a_valid,
    input  logic        a_ready,
    output logic [31:0] a_addr,
    output logic [7:0]  a_len,                          // 几个字，减 1
    input  logic        r_valid,
    output logic        r_ready,
    input  logic [31:0] r_data,
    input  logic        r_err,
    input  logic        r_last,
    // 性能事件
    output logic        ev_miss
);
    localparam bit HAS  = (BYTES != 0);
    localparam int SETS = HAS ? BYTES / WAYS / LINE_BYTES : 2;
    localparam int LW   = LINE_BYTES / 4;               // 一行几个字
    localparam int OW   = $clog2(LW);                   // 行内的字号有几位
    localparam int SW   = $clog2(SETS);
    localparam int TW   = 30 - OW - SW;
    localparam int WW   = (WAYS > 1) ? $clog2(WAYS) : 1;

    typedef enum logic [1:0] {CLEAR, READY, REQ, DATA} state_t;
    state_t state;

    // ── 地址的三段：tag | 组号 | 行内字号 | 00 ──
    logic [OW-1:0] f1_word;
    logic [SW-1:0] f1_set, f2_set;
    logic [TW-1:0] f2_tag;
    assign f1_word = f1_pc[2 +: OW];
    assign f1_set  = f1_pc[2 + OW +: SW];
    assign f2_set  = f2_pc[2 + OW +: SW];
    assign f2_tag  = f2_pc[31 -: TW];

    // ── 正在进行的那次读：从发请求到最后一个字 ──
    logic [31:2]   req_addr;                            // 整行时是行首
    logic          req_line;                            // 1 = 取一整行，0 = 只取一个字
    logic [OW-1:0] beat;
    logic [WW-1:0] victim;                              // 新的一行放进哪一路
    logic          bad;                                 // 这一行里有字读错了，整行不能用
    logic [SW-1:0] req_set;
    assign req_set = req_addr[2 + OW +: SW];

    // ───────────────────────── 查 ─────────────────────────
    logic            cached, look, hit, look_ok;
    logic [WAYS-1:0] way_hit;
    logic [WAYS-1:0][31:0] data_q;                      // 各路读出来的字
    logic [31:0]     way_data;                          // 命中的那一路的字，没命中时是 0
    logic            tag_we, data_we, tag_valid;
    logic [SW-1:0]   tag_waddr, clear_set;
    logic [WW-1:0]   next_victim;
    assign cached = HAS && f2_pc[31];
    assign look   = f2_valid && cached && look_ok && state != CLEAR;
    assign hit    = look && way_hit != '0;

    generate
        if (HAS) begin : g_ram
            for (genvar w = 0; w < WAYS; w++) begin : g_way
                logic          rd_valid;
                logic [TW-1:0] rd_tag;
                ram #(.DEPTH(SETS), .WIDTH(TW + 1)) u_tag (
                    .clk, .raddr (f1_set), .rdata ({rd_valid, rd_tag}),
                    .we (tag_we && (state == CLEAR || victim == WW'(w))), .waddr (tag_waddr),
                    .wdata ({tag_valid, req_addr[31 -: TW]})
                );
                ram #(.DEPTH(SETS * LW), .WIDTH(32)) u_data (
                    .clk, .raddr ({f1_set, f1_word}), .rdata (data_q[w]),
                    .we (data_we && victim == WW'(w)), .waddr ({req_set, beat}), .wdata (r_data)
                );
                assign way_hit[w] = rd_valid && rd_tag == f2_tag;
            end
            always_comb begin                           // 与或结构：最多一路命中，不需要先后次序
                way_data = '0;
                for (int w = 0; w < WAYS; w++)
                    way_data = way_data | (data_q[w] & {32{look && way_hit[w]}});
            end
            // 读的那个周期刚好在写同一个地址：这次查的不算，下个周期重查。
            // 比较放在 F2 做：把上个周期写了哪里记下来，和 f2_pc 比。
            // 要是在 F1 比，就得排在选地址的后面，太晚了
            logic               tag_we_q, data_we_q;
            logic [SW-1:0]      tag_set_q;
            logic [SW+OW-1:0]   data_addr_q;
            always_ff @(posedge clk) begin
                tag_we_q    <= tag_we;
                tag_set_q   <= tag_waddr;
                data_we_q   <= data_we;
                data_addr_q <= {req_set, beat};
            end
            assign look_ok = !(tag_we_q && tag_set_q == f2_set)
                             && !(data_we_q && data_addr_q == {f2_set, f2_pc[2 +: OW]});

            // 替换：记住每组最近用过的那一路，换掉它的下一路。两路时就是 LRU
            logic [WW-1:0] mru [SETS];
            logic [WW-1:0] hit_way;
            always_comb begin
                hit_way = '0;
                for (int w = 0; w < WAYS; w++) if (way_hit[w]) hit_way = WW'(w);
            end
            always_ff @(posedge clk) begin
                if (state == CLEAR)    mru[clear_set] <= '0;
                else if (state == REQ) mru[req_set]   <= victim;
                else if (hit)          mru[f2_set]    <= hit_way;
            end
            assign next_victim = (WAYS > 1) ? mru[f2_set] + 1'b1 : '0;
        end else begin : g_none
            assign way_hit     = '0;
            assign data_q      = '0;
            assign way_data    = '0;
            assign look_ok     = 1'b0;
            assign next_victim = '0;
        end
    endgenerate

    // 总线上刚到的字，正是 F2 在等的那个：直接转交
    logic fwd;
    assign fwd       = state == DATA && r_valid && f2_valid
                       && f2_pc == (req_line ? {req_addr[31:2+OW], beat} : req_addr);
    assign rsp_valid = hit || fwd;
    assign rsp_data  = way_data | (r_data & {32{!hit}});
    assign rsp_err   = !hit && r_err;

    // ───────────────────────── 取 ─────────────────────────
    // 不经过 cache 的字可以当场发请求；cache 没命中要先登记，下个周期再发，
    // 免得 tag 比较的结果直通总线。
    // 设备区的地址只有在确定要执行时才取：设备的寄存器读一次可能就变了，不能试探
    logic miss, single;
    assign miss   = look && way_hit == '0;
    assign single = f2_valid && !cached && f2_room && (f2_pc[31] || nonspec);

    logic start;
    assign start = state == READY && !inval && (miss || single);
    always_ff @(posedge clk) begin
        if (rst) begin
            state     <= CLEAR;
            clear_set <= '0;
        end else begin
            case (state)
                CLEAR: begin                            // tag 逐组写 0；复位之后和 fence.i 都走这里
                    clear_set <= clear_set + 1'b1;
                    if (clear_set == '1 || !HAS) state <= READY;
                end
                READY: begin
                    if (inval && !inval_done) state <= CLEAR;
                    if (start) state <= (single && a_ready) ? DATA : REQ;
                end
                REQ: if (a_ready) state <= DATA;
                default: if (r_valid && r_last) state <= READY;
            endcase
        end
        if (start) begin
            req_addr <= miss ? {f2_pc[31:2+OW], OW'(0)} : f2_pc;
            req_line <= miss;
            victim   <= next_victim;
            beat     <= '0;
            bad      <= 1'b0;
        end else if (state == DATA && r_valid) begin
            beat <= beat + 1'b1;
            bad  <= bad || r_err;
        end
    end

    // 换掉一行分两步：开始时先把旧 tag 作废，因为数据马上要被一个字一个字地覆盖；
    // 整行到齐才写上新 tag
    assign tag_we    = state == CLEAR || (req_line && state == REQ)
                       || (req_line && state == DATA && r_valid && r_last);
    assign tag_waddr = (state == CLEAR) ? clear_set : req_set;
    assign tag_valid = state == DATA && !bad && !r_err;
    assign data_we   = state == DATA && r_valid && req_line;

    always_ff @(posedge clk) inval_done <= !rst && state == CLEAR && (clear_set == '1 || !HAS);

    assign a_valid = state == REQ || (state == READY && !inval && single);
    assign a_addr  = {(state == REQ) ? req_addr : f2_pc, 2'b00};
    assign a_len   = (state == REQ && req_line) ? 8'(LW - 1) : 8'd0;
    assign r_ready = 1'b1;
    assign ev_miss = start && miss;
endmodule
