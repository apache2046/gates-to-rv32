// 一个会听总线的小 cache（直接映射）。每一行除了 tag，还记着一个状态：
//   I  没有这一行
//   S  有，别人可能也有；和内存里的一样，只能读
//   E  只有我有，还没改过，和内存一样（MESI = 1 时才用到）
//   M  只有我有，改过了，内存里那份是旧的
// 处理器一侧：req 保持到 ready。命中的当个周期就做完；要用总线的，轮到的那个周期做完。
// 总线一次只做一件事，一个周期做完：真实的总线要拆成很多个周期，这里先不管它。
module snoop_cache #(
    parameter int AW    = 8,                            // 字地址有几位
    parameter int LINES = 4,                            // 2 的幂
    parameter int WORDS = 4,                            // 2 的幂，至少 2
    parameter bit MESI  = 1'b0,
    localparam int OW = $clog2(WORDS),
    localparam int IW = $clog2(LINES),
    localparam int LA = AW - OW,                        // 行号有几位
    localparam int LB = 32 * WORDS                      // 一行多少位
) (
    input  logic          clk,
    input  logic          rst,
    input  logic          req,
    input  logic          we,
    input  logic [AW-1:0] addr,
    input  logic [31:0]   wdata,
    output logic          ready,
    output logic [31:0]   rdata,
    // 我要用总线
    output logic          breq,
    output logic [1:0]    bkind,
    output logic [LA-1:0] bline,                        // 哪一行
    output logic [LB-1:0] bwdata,                       // 写回时的整行
    input  logic          bgnt,                         // 轮到我了，这个周期就做完
    input  logic [LB-1:0] brdata,
    input  logic          bshared,                      // 别的 cache 里也有这一行
    // 别人在用总线，我听着
    input  logic          svalid,
    input  logic [1:0]    skind,
    input  logic [LA-1:0] sline,
    output logic          s_have,                       // 我也有
    output logic          sdirty,                       // 我这份才是新的
    output logic [LB-1:0] sdata
);
    // 总线上的四种请求：读一行；读一行并且要改它；已经有了，只要别人作废；写回
    localparam logic [1:0] RD = 2'd0, RDX = 2'd1, UPG = 2'd2, WB = 2'd3;
    localparam logic [1:0] I = 2'd0, S = 2'd1, E = 2'd2, M = 2'd3;
    localparam int TW = LA - IW;

    logic [LINES-1:0][1:0]    state;
    logic [LINES-1:0][TW-1:0] tag;
    logic [LB-1:0]            data [LINES];

    // ── 自己这边 ──
    logic [TW-1:0] a_tag;
    logic [IW-1:0] a_idx;
    logic [OW-1:0] a_word;
    assign {a_tag, a_idx, a_word} = addr;
    logic have, hit, stolen;
    assign have = state[a_idx] != I && tag[a_idx] == a_tag;
    // 读：有就行。写：得只有我有
    assign hit = have && (!we || state[a_idx] == M || state[a_idx] == E);
    // 这个周期别人正好来拿这一行：我的写先让一让，下个周期再说
    assign stolen = we && svalid && sline == addr[AW-1:OW];
    assign ready  = req && ((hit && !stolen) || (bgnt && bkind != WB));
    assign rdata  = have ? data[a_idx][32 * a_word +: 32] : brdata[32 * a_word +: 32];

    assign breq   = req && !hit;
    assign bwdata = data[a_idx];
    always_comb begin
        bline = addr[AW-1:OW];
        if (!have && state[a_idx] == M) begin           // 这一格里是别的行，改过：先写回
            bkind = WB;
            bline = {tag[a_idx], a_idx};
        end else if (!we)  bkind = RD;
        else if (have)     bkind = UPG;
        else               bkind = RDX;
    end

    // ── 听别人的 ──
    logic [IW-1:0] s_idx;
    assign s_idx  = sline[IW-1:0];
    assign s_have = svalid && state[s_idx] != I && tag[s_idx] == sline[LA-1:IW];
    assign sdirty = s_have && state[s_idx] == M;
    assign sdata  = data[s_idx];

    logic [LB-1:0] line;                                // 要存进去的整行：该改的那个字换成新的
    always_comb begin
        line = have ? data[a_idx] : brdata;
        if (we) line[32 * a_word +: 32] = wdata;
    end
    always_ff @(posedge clk) begin
        if (rst) state <= '0;
        else begin
            if (s_have) state[s_idx] <= (skind == RD) ? S : I;
            if (req && hit && we && !stolen) state[a_idx] <= M;             // E 变 M，不用告诉别人
            if (bgnt) begin
                if (bkind == WB)      state[a_idx] <= I;
                else if (we)          state[a_idx] <= M;
                else if (MESI && !bshared) state[a_idx] <= E;
                else                  state[a_idx] <= S;
            end
        end
        if (ready && (we || !have)) data[a_idx] <= line;
        if (bgnt && bkind != WB) tag[a_idx] <= a_tag;
    end
endmodule
