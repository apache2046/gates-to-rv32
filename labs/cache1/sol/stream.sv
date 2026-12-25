// 边取回来边交货的直接映射 cache。端口和 icache_dm 完全相同，命中时也完全相同；
// 不同在 refill：总线上到了等着的那个字，当场交给处理器，并且当场收下一个地址，不等整行到齐。
module stream #(
    parameter int LINES = 64,
    parameter int WORDS = 4
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        req,
    input  logic [31:2] addr,
    output logic        ready,
    output logic        valid,
    output logic [31:0] rdata,
    output logic        mem_req,
    output logic [31:0] mem_addr,
    input  logic        mem_ack,
    input  logic        mem_rvalid,
    input  logic [31:0] mem_rdata,
    output logic        miss
);
    localparam int OW = $clog2(WORDS);
    localparam int IW = $clog2(LINES);
    localparam int TW = 32 - 2 - OW - IW;

    typedef enum logic [1:0] {LOOKUP, REQUEST, FILL, REPLAY} state_t;
    state_t state;

    logic [31:2]   a;
    logic          look;
    logic          pend;                                // refill 期间：a 还没有交货
    logic [TW-1:0] a_tag;
    logic [IW-1:0] a_index;
    assign {a_tag, a_index} = a[31:2 + OW];

    logic [31:2+OW] line;                               // 正在取的是哪一行；a 可能已经换成下一个地址了
    logic [TW-1:0]  l_tag;
    logic [IW-1:0]  l_index;
    assign {l_tag, l_index} = line;

    logic [IW-1:0] r_index;
    logic [OW-1:0] r_word;
    assign {r_index, r_word} = (state == REPLAY) ? a[2 +: IW + OW] : addr[2 +: IW + OW];

    logic [31:0]      data [LINES * WORDS];
    logic [TW-1:0]    tags [LINES];
    logic [LINES-1:0] valids;
    logic [31:0]      data_q;
    logic [TW-1:0]    tag_q;
    logic             valid_q;
    logic [OW-1:0]    beat;
    logic             fill, last;
    assign fill = state == FILL && mem_rvalid;
    assign last = fill && beat == '1;
    always_ff @(posedge clk) begin
        data_q  <= (fill && {l_index, beat} == {r_index, r_word}) ? 'x : data[{r_index, r_word}];
        tag_q   <= (last && l_index == r_index) ? 'x : tags[r_index];
        valid_q <= valids[r_index];
        if (fill) data[{l_index, beat}] <= mem_rdata;
        if (last) tags[l_index] <= l_tag;
    end

    // 总线上刚到的字正是 a 要的：直接交货
    logic match, fwd;
    assign match = valid_q && tag_q == a_tag;
    assign fwd   = fill && pend && a == {line, beat};

    assign valid = (look && match) || fwd;
    assign rdata = fwd ? mem_rdata : data_q;
    assign miss  = look && !match;
    assign ready = (state == LOOKUP && !miss) || fwd;   // 交了货，手就空了，当场收下一个
    assign mem_req  = state == REQUEST;
    assign mem_addr = {line, OW'(0), 2'b00};

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= LOOKUP;
            look   <= 1'b0;
            valids <= '0;
        end else begin
            if (req && ready) a <= addr;
            case (state)
                LOOKUP: begin
                    look <= req && ready;
                    if (miss) begin
                        state <= REQUEST;
                        line  <= a[31:2 + OW];
                        pend  <= 1'b1;
                    end
                end
                REQUEST: if (mem_ack) begin
                    state <= FILL;
                    beat  <= '0;
                end
                FILL: if (mem_rvalid) begin
                    beat <= beat + 1'b1;
                    if (fwd) pend <= req;               // 收下的新地址多半是下一个字，接着在总线上等它
                    if (last) begin
                        valids[l_index] <= 1'b1;
                        state           <= REPLAY;      // 还有没交货的，查一遍 RAM；没有就空走一个周期
                    end
                end
                default: begin
                    look  <= pend;
                    state <= LOOKUP;
                end
            endcase
        end
    end
endmodule
