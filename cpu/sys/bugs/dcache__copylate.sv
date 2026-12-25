// 数据 cache，以及数据总线上的一切读写。它只认得“读一个字”“写一个字里的几个字节”；
// 字节对齐、符号扩展、原子操作都在 lsu.sv 里。
//
// 时间：X 段把地址送给 RAM，M 段拿到 tag 和数据。命中当场完成；没命中 M 段就停在原地，
//       同一个地址一遍遍地重查，等 refill 把那一行填好，它自然就命中了，不需要“重放”。
//
// 写策略（WRITEBACK）：
//   1  写回 + 写分配：store 只改 cache，行变脏；脏行被换掉时才写回存储器
//   0  写穿 + 不分配：每个 store 都写存储器，命中时顺便改 cache
// BYTES = 0 时没有 cache，每次访问都上总线。地址第 31 位是 0 的设备区永远不进 cache。
//
// 次序：读总线之前，写缓冲必须已经全空。于是读到的总是最新的，设备看到的先后也和程序一致。
module dcache #(
    parameter int BYTES      = 4096,
    parameter int WAYS       = 2,
    parameter int LINE_BYTES = 16,
    parameter bit WRITEBACK  = 1'b1,
    parameter int WBUF       = 4                        // 最多攒几个 store 不等应答；0 = 都等
) (
    input  logic        clk,
    input  logic        rst,
    // X 段：下个周期要查的地址
    /* verilator lint_off UNUSEDSIGNAL */               // 只用中间几位，高位到 M 段再比较
    input  logic [31:0] x_addr,
    /* verilator lint_on UNUSEDSIGNAL */
    // M 段：req 保持到 done 为止，其余输入在这期间不变
    input  logic        req,
    input  logic        we,
    input  logic [31:0] addr,
    input  logic [31:0] wdata,
    input  logic [3:0]  strb,
    input  logic        stay,                           // 下个周期还是它：接着查 addr
    output logic        done,
    // tag 比较的结果是整个核里最晚到的信号。不等它，先按两种可能算好 done：
    // done_if[1] 是有一路相符的话，done_if[0] 是没有的话；done = done_if[way_match]
    output logic        way_match,
    output logic [1:0]  done_if,
    output logic        err,                            // 和 done 一起：总线报错，这次访问没有生效
    output logic [31:0] rdata,
    // fence.i：脏行全部写回，然后整个作废
    input  logic        flush,                          // 一直为 1，直到 flush_done
    output logic        flush_done,
    // 数据总线
    output logic        a_valid,
    input  logic        a_ready,
    output logic [31:0] a_addr,
    output logic        a_write,
    output logic [7:0]  a_len,
    output logic        w_valid,
    input  logic        w_ready,
    output logic [31:0] w_data,
    output logic [3:0]  w_strb,
    output logic        w_last,
    input  logic        r_valid,
    output logic        r_ready,
    input  logic [31:0] r_data,
    input  logic        r_err,
    input  logic        r_last,
    // 性能事件
    output logic        ev_access,
    output logic        ev_miss,
    output logic        ev_writeback
);
    localparam bit HAS  = (BYTES != 0);
    localparam bit WB   = HAS && WRITEBACK;
    localparam int SETS = HAS ? BYTES / WAYS / LINE_BYTES : 2;
    localparam int LW   = LINE_BYTES / 4;               // 一行几个字
    localparam int OW   = $clog2(LW);
    localparam int SW   = $clog2(SETS);
    localparam int TW   = 30 - OW - SW;
    localparam int WW   = (WAYS > 1) ? $clog2(WAYS) : 1;
    // 写缓冲：写回时要放得下一行；写穿时按 WBUF
    localparam int WBD  = WB ? LW : (WBUF < 2) ? 2 : WBUF;

    typedef enum logic [3:0] {
        READY,
        REFILL,                                         // 取一整行
        READ_WAIT,                                      // 不经过 cache 的读：等数据
        WRITE_WAIT,                                     // 要等应答的写
        FAULT,                                          // 总线报错：晚一个周期再告诉流水线
        SCAN_READ, SCAN_CHECK, SCAN_COPY, SCAN_DRAIN    // 逐行检查：脏的写回，然后作废
    } state_t;
    state_t state;

    logic [OW-1:0] word;
    logic [SW-1:0] set;
    logic [TW-1:0] tag;
    assign word = addr[2 +: OW];
    assign set  = addr[2 + OW +: SW];
    assign tag  = addr[31 -: TW];

    // ── 写缓冲 ──
    logic        wb_push, wb_line, wb_full, wb_idle, wb_err;
    logic [31:0] wb_addr, wb_data;
    logic [3:0]  wb_strb;
    logic        wb_a_valid;
    logic [31:0] wb_a_addr;
    logic [7:0]  wb_a_len;
    wbuf #(.DEPTH(WBD), .LINE_WORDS(LW)) u_wbuf (
        .clk, .rst,
        .push (wb_push), .push_addr (wb_addr), .push_data (wb_data), .push_strb (wb_strb),
        .push_line (wb_line),
        .full (wb_full), .idle (wb_idle), .err (wb_err),
        .hold (state == REFILL),                        // 换出的脏行先存着，refill 结束再写
        .a_valid (wb_a_valid), .a_ready, .a_addr (wb_a_addr), .a_len (wb_a_len),
        .w_valid, .w_ready, .w_data, .w_strb, .w_last, .r_valid, .r_err
    );

    // ───────────────────────── 查 ─────────────────────────
    logic            cached, look, look_ok, hit, miss;
    logic [WAYS-1:0] way_hit;
    logic [31:0]     way_data;
    logic            hit_dirty;                         // 命中的那一行已经是脏的
    assign cached = HAS && addr[31];
    assign look   = req && cached && look_ok && state == READY;
    assign hit    = look && way_hit != '0;
    assign miss   = look && way_hit == '0;

    // ───────────────────────── M 段的请求怎么处理 ─────────────────────────
    logic mem_write, posted, mem_read, fill;
    // 写存储器：交给写缓冲。写存储区的可以不等应答；写设备的一定等，出错才能精确地报告
    assign mem_write = req && we && state == READY && !wb_full && (cached ? !WB && look_ok : 1'b1);
    assign posted    = addr[31] && WBUF != 0;
    // 不经过 cache 的读，和要取一整行的 miss：都等写缓冲空了再开始
    assign mem_read  = req && !we && !cached && state == READY && wb_idle;
    assign fill      = miss && (!we || WB) && wb_idle;

    assign done_if[0] = (mem_write && posted)
                        || (state == READ_WAIT && r_valid && !r_err)
                        || (state == WRITE_WAIT && wb_idle && !wb_err)
                        || state == FAULT;
    assign done_if[1] = done_if[0] || (look && (!we || WB));
    assign way_match  = way_hit != '0;
    assign done       = done_if[way_match];
    assign err        = state == FAULT;
    assign rdata = way_data | (r_data & {32{state == READ_WAIT}});

    // ───────────────────────── refill ─────────────────────────
    logic          fill_wait;                           // 请求还没有被接受
    logic [OW-1:0] beat;
    logic          bad;
    logic [WW-1:0] victim, next_victim;
    logic          fill_beat, fill_bad;
    assign fill_beat = state == REFILL && r_valid;
    assign fill_bad  = fill_beat && r_last && (bad || r_err);

    // 把一行抄进写缓冲（换出脏行、fence.i 都用它）：每个周期读一个字，下个周期放进去。
    // 换出时它和 refill 同时开始：总线的第 i 个字最早在第 i 个字被抄走的下一个周期才到，
    // 不会先被覆盖
    logic          copy_start, copying, copy_push;
    logic [OW:0]   copy_cnt;                            // 最高位是 1：读完了
    logic [OW-1:0] copy_word;
    logic [SW-1:0] copy_set;
    logic [WW-1:0] copy_way;
    logic [TW-1:0] copy_tag, start_tag;
    logic [WAYS-1:0][TW-1:0] way_tag;
    logic [WAYS-1:0]         way_dirty;                 // 有效而且是脏的
    logic [WAYS-1:0][31:0]   way_word;
    assign copying = WB && !copy_cnt[OW] && !(state == REFILL && fill_wait);

    // 逐行检查：scan = {组号, 路号}
    localparam int CW = SW + WW;
    logic [CW-1:0] scan;
    logic [SW-1:0] scan_set;
    logic [WW-1:0] scan_way;
    logic          boot;                                // 刚复位：tag 里是乱的，不能当真，只管清掉
    logic          scan_clear, scan_last;
    assign {scan_set, scan_way} = scan;
    assign scan_last  = scan == {{SW{1'b1}}, WW'(WAYS - 1)};
    assign scan_clear = (state == SCAN_CHECK && (boot || !way_dirty[scan_way]))
                        || (state == SCAN_COPY && !copying && !copy_push);
    assign copy_start = (fill && way_dirty[next_victim])
                        || (state == SCAN_CHECK && !boot && way_dirty[scan_way] && wb_idle);
    assign start_tag  = way_tag[(state == READY) ? next_victim : scan_way];

    always_ff @(posedge clk) begin
        if (rst) begin
            state      <= HAS ? SCAN_READ : READY;
            boot       <= HAS;
            scan       <= '0;
            flush_done <= 1'b0;
        end else begin
            flush_done <= 1'b0;
            case (state)
                READY: begin
                    if (fill)                      state <= REFILL;
                    if (mem_read && a_ready)       state <= READ_WAIT;
                    if (mem_write && !posted)      state <= WRITE_WAIT;
                    if (flush && !flush_done)      state <= HAS ? SCAN_READ : SCAN_DRAIN;
                end
                REFILL:     if (r_valid && r_last) state <= fill_bad ? FAULT : READY;
                READ_WAIT:  if (r_valid)           state <= r_err ? FAULT : READY;
                WRITE_WAIT: if (wb_idle)           state <= wb_err ? FAULT : READY;
                FAULT:      state <= READY;
                SCAN_READ:  state <= SCAN_CHECK;
                SCAN_CHECK, SCAN_COPY: begin
                    if (copy_start) state <= SCAN_COPY;
                    if (scan_clear) begin
                        state <= scan_last ? SCAN_DRAIN : SCAN_READ;
                        scan  <= scan_last ? '0
                                 : (scan_way == WW'(WAYS - 1)) ? {scan_set + 1'b1, WW'(0)}
                                 : scan + 1'b1;
                    end
                end
                default: if (wb_idle) begin                 // SCAN_DRAIN
                    state      <= READY;
                    boot       <= 1'b0;
                    flush_done <= !boot;
                end
            endcase
        end
    end

    always_ff @(posedge clk) begin
        if (fill) begin
            victim    <= next_victim;
            fill_wait <= 1'b1;
            beat      <= '0;
            bad       <= 1'b0;
        end else begin
            if (a_ready)   fill_wait <= 1'b0;
            if (fill_beat) begin
                beat <= beat + 1'b1;
                bad  <= bad || r_err;
            end
        end
        if (rst) copy_cnt <= {1'b1, OW'(0)};
        else if (copy_start) begin
            copy_cnt <= '0;
            copy_set <= (state == READY) ? set : scan_set;
            copy_way <= (state == READY) ? next_victim : scan_way;
            copy_tag <= start_tag;
        end else if (copying) copy_cnt <= copy_cnt + 1'b1;
        copy_push <= !rst && copying;
        copy_word <= copy_cnt[OW-1:0];
    end

    // 放进写缓冲的，要么是正在抄的行，要么是 M 段的 store
    assign wb_push = copy_push || mem_write;
    assign wb_line = copy_push;
    assign wb_addr = copy_push ? {copy_tag, copy_set, copy_word, 2'b00} : addr;
    assign wb_data = copy_push ? way_word[copy_way] : wdata;
    assign wb_strb = copy_push ? 4'b1111 : strb;

    // ───────────────────────── tag 和数据的 RAM ─────────────────────────
    generate
        if (HAS) begin : g_ram
            // 读口：平时看 X 段的下一条；M 段走不了就一直看 M 段的；抄行、逐行检查时归它们用
            logic [SW-1:0] rd_set;
            logic [OW-1:0] rd_word;
            always_comb begin
                {rd_set, rd_word} = stay ? {set, word} : x_addr[2 +: SW + OW];
                if (copying)                 {rd_set, rd_word} = {copy_set, copy_cnt[OW-1:0]};
                else if (state == SCAN_READ || state == SCAN_CHECK) rd_set = scan_set;
            end

            // 写口。数据：store 命中，或者 refill 来的字
            logic [WAYS-1:0] data_way, tag_way;
            logic [3:0]      data_we;
            logic [31:0]     data_in;
            logic [OW-1:0]   data_word;
            logic            store_hit;
            assign store_hit = hit && we && (WB || mem_write);
            assign data_way  = store_hit ? way_hit : (WAYS'(1) << victim);
            assign data_we   = store_hit ? strb : {4{fill_beat}};
            assign data_in   = store_hit ? wdata : r_data;
            assign data_word = store_hit ? word : beat;

            // tag：refill 一开始就写好，M 段停着，没有别人会看到这个半成品；取错了最后再作废。
            // store 第一次写干净的行：标成脏的。逐行检查：清掉
            logic            tag_we;
            logic [TW+1:0]   tag_in;                    // {有效, 脏, tag}
            logic            mark_dirty;
            assign mark_dirty = WB && store_hit && !hit_dirty;
            assign tag_we     = mark_dirty || scan_clear || fill_bad
                                || (state == REFILL && fill_wait);
            assign tag_way    = mark_dirty ? way_hit
                                : scan_clear ? (WAYS'(1) << scan_way) : (WAYS'(1) << victim);
            assign tag_in     = {!scan_clear && !fill_bad, mark_dirty, tag};

            logic [SW-1:0] tag_set;
            assign tag_set = scan_clear ? scan_set : set;

            for (genvar w = 0; w < WAYS; w++) begin : g_way
                logic rd_valid, rd_dirty;
                ram #(.DEPTH(SETS), .WIDTH(TW + 2)) u_tag (
                    .clk, .raddr (rd_set), .rdata ({rd_valid, rd_dirty, way_tag[w]}),
                    .we (tag_we && tag_way[w]), .waddr (tag_set), .wdata (tag_in)
                );
                ram #(.DEPTH(SETS * LW), .WIDTH(32), .LANE(8)) u_data (
                    .clk, .raddr ({rd_set, rd_word}), .rdata (way_word[w]),
                    .we (data_we & {4{data_way[w]}}), .waddr ({set, data_word}), .wdata (data_in)
                );
                assign way_hit[w]   = rd_valid && way_tag[w] == tag;
                assign way_dirty[w] = WB && rd_valid && rd_dirty;
            end
            // 读的同时正在写同一个地址：这次查到的作废，下个周期重查。
            // 常见的情形是 store 后面紧跟着读同一个字的 load，多花一个周期。
            // 比较放在 M 段做：把上个周期写了哪里记下来，和 M 段的地址比（查它用的就是这个地址）
            logic             tag_we_q, data_we_q;
            logic [SW-1:0]    tag_set_q;
            logic [SW+OW-1:0] data_addr_q;
            always_ff @(posedge clk) begin
                tag_we_q    <= tag_we;
                tag_set_q   <= tag_set;
                data_we_q   <= data_we != '0;
                data_addr_q <= {set, data_word};
            end
            assign look_ok = !(tag_we_q && tag_set_q == set)
                             && !(data_we_q && data_addr_q == {set, word});

            always_comb begin
                way_data  = '0;
                hit_dirty = 1'b0;
                for (int w = 0; w < WAYS; w++) begin
                    way_data  = way_data | (way_word[w] & {32{look && way_hit[w]}});
                    hit_dirty = hit_dirty || (way_hit[w] && way_dirty[w]);
                end
            end

            // 替换：每组记住最近用过的一路，换掉它的下一路。两路时就是 LRU
            logic [WW-1:0] mru [SETS];
            logic [WW-1:0] hit_way;
            always_comb begin
                hit_way = '0;
                for (int w = 0; w < WAYS; w++) if (way_hit[w]) hit_way = WW'(w);
            end
            always_ff @(posedge clk) begin
                if (scan_clear) mru[scan_set] <= '0;
                else if (look)  mru[set]      <= hit ? hit_way : fill ? next_victim : mru[set];
            end
            assign next_victim = (WAYS > 1) ? mru[set] + 1'b1 : '0;
        end else begin : g_none
            assign way_hit     = '0;
            assign way_tag     = '0;
            assign way_dirty   = '0;
            assign way_word    = '0;
            assign way_data    = '0;
            assign hit_dirty   = 1'b0;
            assign look_ok     = 1'b0;
            assign next_victim = '0;
        end
    endgenerate

    // ───────────────────────── 总线 ─────────────────────────
    // 读和写不会同时在进行（读要等写缓冲空），所以请求通道直接合在一起
    assign a_valid = wb_a_valid || mem_read || (state == REFILL && fill_wait);
    assign a_write = wb_a_valid;
    assign a_addr  = wb_a_valid ? wb_a_addr : (state == REFILL) ? {tag, set, OW'(0), 2'b00} : addr;
    assign a_len   = wb_a_valid ? wb_a_len : (state == REFILL) ? 8'(LW - 1) : 8'd0;
    assign r_ready = 1'b1;

    assign ev_access    = done && cached;
    assign ev_miss      = fill || (mem_write && cached && !hit);
    assign ev_writeback = copy_start;
endmodule
