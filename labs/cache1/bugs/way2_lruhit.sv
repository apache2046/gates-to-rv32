// 两路组相联的只读 cache。和 icache_dm 只差三处：每组有两个位置可放，命中的那一路要选出来，
// miss 的时候换掉最近没用过的那一路（LRU，每组记 1 位就够）。端口和时序完全相同，可以直接替换。
module icache_2way #(
    parameter int LINES = 64,                           // 一共多少行，两路合计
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
    localparam int SETS = LINES / 2;
    localparam int OW = $clog2(WORDS);
    localparam int IW = $clog2(SETS);                   // 组数是行数的一半，index 少一位，tag 多一位
    localparam int TW = 32 - 2 - OW - IW;

    typedef enum logic [1:0] {LOOKUP, REQUEST, FILL, REPLAY} state_t;
    state_t state;

    logic [31:2]   a;
    logic          look;
    logic [TW-1:0] a_tag;
    logic [IW-1:0] a_index;
    assign {a_tag, a_index} = a[31:2 + OW];

    logic [IW-1:0] r_index;
    logic [OW-1:0] r_word;
    assign {r_index, r_word} = (state == REPLAY) ? a[2 +: IW + OW] : addr[2 +: IW + OW];

    logic [OW-1:0] beat;
    logic          last;
    logic          victim;                              // 这次 refill 写进哪一路
    assign last = state == FILL && mem_rvalid && beat == '1;

    // 两路一模一样，用 generate 写一次
    logic [1:0]       way_match;
    logic [1:0][31:0] way_data;
    for (genvar w = 0; w < 2; w++) begin : g_way
        logic [31:0]     data [SETS * WORDS];
        logic [TW-1:0]   tags [SETS];
        logic [SETS-1:0] valids;
        logic [31:0]     data_q;
        logic [TW-1:0]   tag_q;
        logic            valid_q;
        logic            we;                            // 这个周期往这一路写
        assign we = state == FILL && mem_rvalid && victim == 1'(w);
        always_ff @(posedge clk) begin
            data_q  <= (we && {a_index, beat} == {r_index, r_word}) ? 'x : data[{r_index, r_word}];
            tag_q   <= (we && a_index == r_index) ? 'x : tags[r_index];
            valid_q <= valids[r_index];
            if (we) data[{a_index, beat}] <= mem_rdata;
            if (we && last) tags[a_index] <= a_tag;
            if (rst) valids <= '0;
            else if (we && last) valids[a_index] <= 1'b1;
        end
        assign way_match[w] = valid_q && tag_q == a_tag;
        assign way_data[w]  = data_q;
    end

    // 每组 1 位：下次 miss 该换哪一路。用过第 0 路，就换第 1 路，反过来也一样
    logic [SETS-1:0] lru;
    logic            used;                              // 这次用的是哪一路
    assign used = way_match[1];

    assign valid = look && way_match != 2'b00;
    assign miss  = look && way_match == 2'b00;
    assign ready = state == LOOKUP && !miss;
    assign rdata = way_data[1] & {32{way_match[1]}} | way_data[0] & {32{way_match[0]}};
    assign mem_req  = state == REQUEST;
    assign mem_addr = {a_tag, a_index, OW'(0), 2'b00};

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= LOOKUP;
            look  <= 1'b0;
            lru   <= '0;
        end else begin
            if (last)  lru[a_index] <= !victim;
            case (state)
                LOOKUP: begin
                    look <= req && ready;
                    if (req && ready) a <= addr;
                    if (miss) begin
                        state  <= REQUEST;
                        victim <= lru[a_index];
                    end
                end
                REQUEST: if (mem_ack) begin
                    state <= FILL;
                    beat  <= '0;
                end
                FILL: if (mem_rvalid) begin
                    beat <= beat + 1'b1;
                    if (last) state <= REPLAY;
                end
                default: begin
                    look  <= 1'b1;
                    state <= LOOKUP;
                end
            endcase
        end
    end
endmodule
