// 练习：先取新的，再写回旧的。
// 下面是 dcache_wb 的原样：要换走的行是 dirty 的，就先整行写回，再去取新的，处理器一直等着。
// 改成：先把旧行抄进一行大的缓冲，马上去取新的；处理器拿到数走了以后，再在后台把缓冲写回去。
// 要想清楚的三件事：
//   · RAM 一个周期只能读一个字。抄旧行和填新行可以同时进行吗？哪个必须走在前面？
//   · 缓冲还没有写完，又来了一次 miss，怎么办？
//   · 刚换走的那一行，还在缓冲里，处理器又要它，会不会从内存里读到旧的？
module evict #(
    parameter int LINES = 64,                           // 多少行，2 的幂
    parameter int WORDS = 4                             // 一行几个字，2 的幂，至少 2
) (
    input  logic        clk,
    input  logic        rst,
    // 处理器一侧：req 和 ready 都为 1 的周期收下一次读或写；
//   做完时 valid 为 1 一个周期，读出的数同时给出
    input  logic        req,
    input  logic        we,                             // 1 = 写
    input  logic [31:2] addr,
    input  logic [3:0]  wstrb,                          // 写哪几个字节
    input  logic [31:0] wdata,
    output logic        ready,
    output logic        valid,
    output logic [31:0] rdata,
    // 存储器一侧：mem_req 保持到 mem_ack。读：之后 mem_rvalid 依次送回一整行；
    // 写：之后用 mem_wvalid / mem_wready 依次送出一整行
    output logic        mem_req,
    output logic        mem_we,
    output logic [31:0] mem_addr,
    input  logic        mem_ack,
    input  logic        mem_rvalid,
    input  logic [31:0] mem_rdata,
    output logic        mem_wvalid,
    input  logic        mem_wready,
    output logic [31:0] mem_wdata,
    // 给统计用，各为 1 一个周期
    output logic        miss,
    output logic        writeback
);
    localparam int OW = $clog2(WORDS);
    localparam int IW = $clog2(LINES);
    localparam int TW = 32 - 2 - OW - IW;

    typedef enum logic [2:0] {LOOKUP, WB_ASK, WB_DATA, REQUEST, FILL, REPLAY} state_t;
    state_t state;

    // 手上的这次访问
    logic [31:2]   a;
    logic          a_we;
    logic [3:0]    a_strb;
    logic [31:0]   a_wdata;
    logic [TW-1:0] a_tag;
    logic [IW-1:0] a_index;
    assign {a_tag, a_index} = a[31:2 + OW];
    logic          look;                                // RAM 的输出对应 a，可以比较
    logic          again;                               // a 还在等，但 RAM 的输出不能用，要重读

    logic [31:0]      data [LINES * WORDS];
    logic [TW-1:0]    tags [LINES];
    logic [LINES-1:0] valids, dirtys;
    logic [31:0]      data_q;
    logic [TW-1:0]    tag_q, old_tag;                   // old_tag：被换走的那一行是谁
    logic             valid_q;
    logic [OW-1:0]    beat;

    // ── 写 RAM 的有两家：refill 一次写一个整字；store 命中，写其中几个字节 ──
    logic          match, store, fill, last;
    logic [3:0]    d_we;
    logic [OW-1:0] d_word;
    logic [31:0]   d_wdata;
    assign match   = valid_q && tag_q == a_tag;
    assign store   = look && match && a_we;
    assign fill    = state == FILL && mem_rvalid;
    assign last    = fill && beat == '1;
    assign d_we    = fill ? 4'b1111 : store ? a_strb : 4'b0000;
    assign d_word  = fill ? beat : a[2 +: OW];
    assign d_wdata = fill ? mem_rdata : a_wdata;

    // ── 读 RAM 的有三家：新来的访问；要重读的 a；写回时把旧行一个字一个字读出来 ──
    logic          evict;
    logic [IW-1:0] r_index;
    logic [OW-1:0] r_word;
    assign evict = state == WB_ASK || state == WB_DATA;
    always_comb begin
        {r_index, r_word} = addr[2 +: IW + OW];
        if (state == REPLAY || again) {r_index, r_word} = a[2 +: IW + OW];
        if (evict) begin                                // 这个字送走了，就去读下一个
            r_index = a_index;
            r_word  = beat + OW'(state == WB_DATA && mem_wready);
        end
    end

    always_ff @(posedge clk) begin
        data_q <= (d_we != '0 && {a_index, d_word} == {r_index, r_word}) ? 'x
                : data[{r_index, r_word}];
        tag_q   <= (last && a_index == r_index) ? 'x : tags[r_index];
        valid_q <= valids[r_index];
        for (int i = 0; i < 4; i++)
            if (d_we[i]) data[{a_index, d_word}][8*i +: 8] <= d_wdata[8*i +: 8];
        if (last) tags[a_index] <= a_tag;
    end

    assign miss      = look && !match;
    assign valid     = look && match;
    assign ready     = state == LOOKUP && !miss && !again;
    assign rdata     = data_q;
    assign writeback = miss && valids[a_index] && dirtys[a_index];

    assign mem_req    = state == WB_ASK || state == REQUEST;
    assign mem_we     = state == WB_ASK;
    assign mem_addr   = {(state == WB_ASK) ? old_tag : a_tag, a_index, OW'(0), 2'b00};
    assign mem_wvalid = state == WB_DATA;
    assign mem_wdata  = data_q;

    // store 命中的那个周期正在写 RAM。这时收下的 load 要是读同一个字，读出来的不能用
    logic take, same;
    assign take = req && ready;
    assign same = store && !we && addr[2 +: IW + OW] == a[2 +: IW + OW];

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= LOOKUP;
            look   <= 1'b0;
            again  <= 1'b0;
            valids <= '0;
            dirtys <= '0;
        end else begin
            if (store) dirtys[a_index] <= 1'b1;
            case (state)
                LOOKUP: begin
                    look  <= (take && !same) || again;
                    again <= take && same;
                    if (take) begin
                        a       <= addr;
                        a_we    <= we;
                        a_strb  <= wstrb;
                        a_wdata <= wdata;
                    end
                    if (miss) begin
                        old_tag <= tag_q;
                        beat    <= '0;
                        if (writeback) state <= WB_ASK; // 旧行改过，先写回去
                        else           state <= REQUEST;
                    end
                end
                WB_ASK: if (mem_ack) state <= WB_DATA;
                WB_DATA: if (mem_wready) begin
                    beat <= beat + 1'b1;                // 送完最后一个字，正好绕回 0
                    if (beat == '1) state <= REQUEST;
                end
                REQUEST: if (mem_ack) state <= FILL;
                FILL: if (mem_rvalid) begin
                    beat <= beat + 1'b1;
                    if (last) begin
                        valids[a_index] <= 1'b1;
                        dirtys[a_index] <= 1'b0;        // 刚取进来，和内存一样
                        state           <= REPLAY;
                    end
                end
                default: begin                          // REPLAY：RAM 正在读 a，下个周期就能比较
                    look  <= 1'b1;
                    state <= LOOKUP;
                end
            endcase
        end
    end
endmodule
