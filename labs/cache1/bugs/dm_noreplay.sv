// 直接映射的只读 cache（取指用）。命中时下一个周期给出数据，每个周期可以收一个新地址；
// 没命中就停住，用一次 burst 把整行从存储器取回来（refill），再把同一个地址查一遍。
module icache_dm #(
    parameter int LINES = 64,                           // 多少行，2 的幂
    parameter int WORDS = 4                             // 一行几个字，2 的幂，至少 2
) (
    input  logic        clk,
    input  logic        rst,
    // 处理器一侧：req 和 ready 都为 1 的周期收下 addr；数据和 valid 一起给出，命中时就在下一个周期
    input  logic        req,
    input  logic [31:2] addr,                           // 取指总是对齐到 4，低两位不用接
    output logic        ready,
    output logic        valid,
    output logic [31:0] rdata,
    // 存储器一侧：mem_req 保持到 mem_ack；之后存储器用 mem_rvalid 依次送回一整行，从行首开始
    output logic        mem_req,
    output logic [31:0] mem_addr,
    input  logic        mem_ack,
    input  logic        mem_rvalid,
    input  logic [31:0] mem_rdata,
    output logic        miss                            // 每次 miss 为 1 一个周期，给统计用
);
    localparam int OW = $clog2(WORDS);                  // 行内字号的位数
    localparam int IW = $clog2(LINES);                  // index 的位数
    localparam int TW = 32 - 2 - OW - IW;               // tag：剩下的高位

    typedef enum logic [1:0] {LOOKUP, REQUEST, FILL, REPLAY} state_t;
    state_t state;

    // 正在查的地址，拆成三段：tag | index | 字号
    logic [31:2]   a;
    logic          look;                                // 这个周期 RAM 的输出对应 a，可以比较
    logic [TW-1:0] a_tag;
    logic [IW-1:0] a_index;
    assign {a_tag, a_index} = a[31:2 + OW];

    // 给 RAM 的地址：平时是新来的，refill 之后把等着的那个重查一遍
    logic [IW-1:0] r_index;
    logic [OW-1:0] r_word;
    assign {r_index, r_word} = (state == REPLAY) ? a[2 +: IW + OW] : addr[2 +: IW + OW];

    // 三块存储：数据、tag，以及每行一位的有效位。有效位用触发器，复位时一次清干净
    logic [31:0]      data [LINES * WORDS];
    logic [TW-1:0]    tags [LINES];
    logic [LINES-1:0] valids;
    logic [31:0]      data_q;
    logic [TW-1:0]    tag_q;
    logic             valid_q;
    logic [OW-1:0]    beat;                             // refill 到了第几个字
    logic             last;
    assign last = state == FILL && mem_rvalid && beat == '1;

    logic             fill;                             // 这个周期往 RAM 里写一个字
    logic             clash;                            // 要读的那一格，这个周期正在写
    assign fill  = state == FILL && mem_rvalid;
    assign clash = fill && {a_index, beat} == {r_index, r_word};
    always_ff @(posedge clk) begin
        data_q  <= clash ? 'x : data[{r_index, r_word}];                // 填行时没有人看，给 x
        tag_q   <= (last && a_index == r_index) ? 'x : tags[r_index];
        valid_q <= valids[r_index];
        if (fill) data[{a_index, beat}] <= mem_rdata;
        if (last) tags[a_index] <= a_tag;               // 整行到齐才写 tag
    end

    logic match;
    assign match = valid_q && tag_q == a_tag;
    assign valid = look && match;                       // 命中
    assign miss  = look && !match;
    assign ready = state == LOOKUP && !miss;
    assign rdata = data_q;
    assign mem_req  = state == REQUEST;
    assign mem_addr = {a_tag, a_index, OW'(0), 2'b00};  // 行首

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= LOOKUP;
            look   <= 1'b0;
            valids <= '0;
        end else begin
            case (state)
                LOOKUP: begin
                    look <= req && ready;
                    if (req && ready) a <= addr;
                    if (miss) state <= REQUEST;
                end
                REQUEST: if (mem_ack) begin
                    state <= FILL;
                    beat  <= '0;
                end
                FILL: if (mem_rvalid) begin
                    beat <= beat + 1'b1;
                    if (last) begin
                        valids[a_index] <= 1'b1;
                        look            <= 1'b1;
                        state           <= LOOKUP;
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
