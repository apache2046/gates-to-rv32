// 参考答案：先取后写回。要换走的 dirty 行抄进一行大的缓冲，马上去取新的一行；处理器走了以后，再在后台写回。
// 新的 miss 要等缓冲写空了才去读内存，所以读到的总是最新的，不用比较地址。
module evict #(
    parameter int LINES = 64,
    parameter int WORDS = 4
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        req,
    input  logic        we,
    input  logic [31:2] addr,
    input  logic [3:0]  wstrb,
    input  logic [31:0] wdata,
    output logic        ready,
    output logic        valid,
    output logic [31:0] rdata,
    output logic        mem_req,
    output logic        mem_we,
    output logic [31:0] mem_addr,
    input  logic        mem_ack,
    input  logic        mem_rvalid,
    input  logic [31:0] mem_rdata,
    output logic        mem_wvalid,
    input  logic        mem_wready,
    output logic [31:0] mem_wdata,
    output logic        miss,
    output logic        writeback
);
    localparam int OW = $clog2(WORDS);
    localparam int IW = $clog2(LINES);
    localparam int TW = 32 - 2 - OW - IW;

    typedef enum logic [2:0] {LOOKUP, WAIT, REQUEST, FILL, REPLAY} state_t;
    typedef enum logic [1:0] {EMPTY, COPY, ASK, SEND} vstate_t;     // 缓冲：空；正在抄；发写请求；送数据
    state_t  state;
    vstate_t vstate;

    logic [31:2]   a;
    logic          a_we;
    logic [3:0]    a_strb;
    logic [31:0]   a_wdata;
    logic [TW-1:0] a_tag;
    logic [IW-1:0] a_index;
    assign {a_tag, a_index} = a[31:2 + OW];
    logic          look, again;

    logic [31:0]      data [LINES * WORDS];
    logic [TW-1:0]    tags [LINES];
    logic [LINES-1:0] valids, dirtys;
    logic [31:0]      data_q;
    logic [TW-1:0]    tag_q, old_tag;
    logic             valid_q, old_dirty;
    logic [OW-1:0]    beat;

    // ── 装换走的那一行 ──
    logic [31:0]      v_data [WORDS];
    logic [TW-1:0]    v_tag;
    logic [IW-1:0]    v_index;
    logic [OW:0]      v_read;                           // 已经读出几个字；最高位是 1：读完了
    logic             v_put;                            // 上个周期读的那个字，这个周期放进来
    logic [OW-1:0]    v_at, v_beat;
    logic             copying;
    assign copying = vstate == COPY && !v_read[OW];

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

    // 抄旧行从发请求的那个周期开始，一个周期一个字；新行的第 i 个字最早在旧的第 i 个字读走以后才写进来
    logic [IW-1:0] r_index;
    logic [OW-1:0] r_word;
    always_comb begin
        {r_index, r_word} = addr[2 +: IW + OW];
        if (state == REPLAY || again) {r_index, r_word} = a[2 +: IW + OW];
        if (copying)                  {r_index, r_word} = {v_index, v_read[OW-1:0]};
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

    assign mem_req    = state == REQUEST || vstate == ASK;
    assign mem_we     = vstate == ASK;
    assign mem_addr   = (vstate == ASK) ? {v_tag, v_index, OW'(0), 2'b00} : {a_tag, a_index, OW'(0), 2'b00};
    assign mem_wvalid = vstate == SEND;
    assign mem_wdata  = v_data[v_beat];

    logic take, same, go;
    assign take = req && ready;
    assign same = store && !we && addr[2 +: IW + OW] == a[2 +: IW + OW];
    assign go   = vstate == EMPTY && (miss || state == WAIT);       // 缓冲空着，可以去取新的一行

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= LOOKUP;
            vstate <= EMPTY;
            look   <= 1'b0;
            again  <= 1'b0;
            v_put  <= 1'b0;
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
                        old_tag   <= tag_q;
                        old_dirty <= writeback;
                        beat      <= '0;
                        state     <= WAIT;
                    end
                end
                WAIT: ;
                REQUEST: if (mem_ack) state <= FILL;
                FILL: if (mem_rvalid) begin
                    beat <= beat + 1'b1;
                    if (last) begin
                        valids[a_index] <= 1'b1;
                        dirtys[a_index] <= 1'b0;
                        state           <= REPLAY;
                    end
                end
                default: begin
                    look  <= 1'b1;
                    state <= LOOKUP;
                end
            endcase
            if (go) state <= REQUEST;

            // 缓冲自己的一套步骤，和上面同时走
            v_put <= copying;
            v_at  <= v_read[OW-1:0];
            if (v_put) v_data[v_at] <= data_q;
            case (vstate)
                EMPTY: if (go && (state == WAIT ? old_dirty : writeback)) begin
                    vstate  <= COPY;
                    v_tag   <= (state == WAIT) ? old_tag : tag_q;
                    v_index <= a_index;
                    v_read  <= '0;
                end
                COPY: begin
                    if (copying) v_read <= v_read + 1'b1;
                    if (state == REPLAY) begin                      // 新行到齐了，总线空出来，开始写回
                        vstate <= ASK;
                        v_beat <= '0;
                    end
                end
                ASK: if (mem_ack) vstate <= SEND;
                default: if (mem_wready) begin
                    v_beat <= v_beat + 1'b1;
                    if (v_beat == '1) vstate <= EMPTY;
                end
            endcase
        end
    end
endmodule
