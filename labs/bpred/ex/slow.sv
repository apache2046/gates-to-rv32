// 练习 slow：这一份 bpred.sv 里有三处写错了。处理器照样每条指令都对，逐条对照全部通过，只是猜错的次数多了。
// make slow 把它和原来那一份的数字并排放：分支、返回、别的跳转各猜错几次。从哪个数坏了、在哪个程序上坏了，倒推是哪一段。
// 分支预测器：取指的同时猜一猜，这个字里有没有会跳走的指令、跳到哪里。
//
//   KIND = 0  不猜，总是接着往下取
//   KIND = 1  静态预测：往回跳的猜成立，往前跳的猜不成立。要先看到指令才能猜，做在 fetch.sv 里
//   KIND = 2  BTB（跳到哪里）+ 按地址查的两位计数器（跳不跳）
//   KIND = 3  计数器改用“地址 xor 全局历史”来查（gshare），函数返回的目标由返回地址栈给出
//
// 按“字”来猜，不按指令：一个取指字里可能有两条压缩指令，也可能只有半条指令，这时还没人知道
// 指令从哪里开始。分支存放在它最后一个半字所在的那个字名下，猜它跳走的时候，整条指令已经取全了。
//
// 猜错只会慢，不会错：每条指令在 M 段都要核对真正的去向。表里的内容再离谱（程序被改写过、
// 不同的程序用过同一个地址）也不影响结果。取指只靠它守住一条：从字的后半进来时，
// 不能说“有一条分支结束在前半”（见 hit），那条分支不在要走的路上，没有指令能去核对它。
module bpred #(
    parameter int KIND        = 3,
    parameter int BTB_ENTRIES = 256,                    // 都是 2 的幂；PHT 不少于 2^HIST_W 项
    parameter int PHT_ENTRIES = 1024
) (
    input  logic                clk,
    input  logic                rst,
    // 查：F1 给地址，下一个周期（F2）出结果
    /* verilator lint_off UNUSEDSIGNAL */               // 下标只用低几位，高位由 f2_pc 去比较
    input  logic [31:1]         f1_pc,
    /* verilator lint_on UNUSEDSIGNAL */
    input  logic [31:1]         f2_pc,
    input  logic                f2_fire,                // F2 的字收进了队列，这一猜算数
    output logic                taken,                  // 这个字里有一条猜它会跳的指令
    output logic                half,                   // 它结束在哪个半字
    output logic [31:0]         target,
    output sys_pkg::bp_meta_t   meta,                   // 此刻的现场，跟着指令走
    // M 段：恢复现场、更新表
    input  logic                flush,
    input  sys_pkg::bp_update_t up
);
    localparam int BI = $clog2(BTB_ENTRIES);
    localparam int PI = $clog2(PHT_ENTRIES);
    localparam int TW = 30 - BI;                        // tag：字地址里不当下标的那些位
    localparam int HW = sys_pkg::HIST_W;
    localparam int RW = sys_pkg::RAS_W;
    localparam int CW = (PI > BI) ? PI : BI;            // 清表用的计数器，照大的那张表

    // 历史 xor 在下标的高几位：低几位要留着区分挨在一起的分支
    function automatic logic [PI-1:0] pht_index(input logic [PI-1:0] word, input logic [HW-1:0] h);
        pht_index = word ^ ((KIND == 3) ? PI'(h) << (PI - HW) : '0);
    endfunction

    generate
        if (KIND < 2) begin : g_none
            assign taken  = 1'b0;
            assign half   = 1'b0;
            assign target = 32'd0;
            assign meta   = '0;
        end else begin : g_table
            // ── RAM 没有复位：先把两张表清一遍，清完之前不猜 ──
            logic [CW:0] clear_cnt;
            logic        clearing;
            assign clearing = !clear_cnt[CW];
            always_ff @(posedge clk)
                if (rst)           clear_cnt <= '0;
                else if (clearing) clear_cnt <= clear_cnt + 1'b1;

            // ── BTB：每项 {有效, tag, 结束在哪个半字, 类别, 目标} ──
            // 只在猜错时才写：跳了就记下来；根本不是分支的指令被当成了分支，就把那一项抹掉
            logic          btb_we, btb_ok, rd_valid, rd_half;
            logic [BI-1:0] btb_raddr, btb_waddr;
            logic [TW-1:0] rd_tag;
            logic [1:0]    rd_kind;
            logic [31:1]   rd_target;
            assign btb_raddr = f1_pc[2 +: BI];
            assign btb_waddr = clearing ? clear_cnt[BI-1:0] : up.last_half[2 +: BI];
            assign btb_we    = clearing || (up.valid && up.wrong && (up.taken || !up.is_cf));
            ram #(.DEPTH(BTB_ENTRIES), .WIDTH(TW + 35)) u_btb (
                .clk,
                .raddr (btb_raddr),
                .rdata ({rd_valid, rd_tag, rd_half, rd_kind, rd_target}),
                .we    (btb_we),
                .waddr (btb_waddr),
                .wdata ({!clearing && up.is_cf, up.last_half[31 -: TW], up.last_half[1],
                         up.kind, up.target[31:1]})
            );
            // 查的时候刚好在写同一项：读出来的作废，当作没有记录。
            // 写了哪里先记下来，到 F2 再和 f2_pc 比
            logic          btb_we_q;
            logic [BI-1:0] btb_waddr_q;
            always_ff @(posedge clk) begin
                btb_we_q    <= btb_we;
                btb_waddr_q <= btb_waddr;
            end
            assign btb_ok = !(btb_we_q && btb_waddr_q == f2_pc[2 +: BI]);

            // 从字的后半进来时，结束在前半的分支与我们无关
            logic hit;
            assign hit = btb_ok && !clearing && rd_valid && rd_tag == f2_pc[31 -: TW]
                         && (rd_half || !f2_pc[1]);

            // ── 两位计数器：11、10 猜跳，01、00 猜不跳。错一次不改主意，错两次才改 ──
            logic [HW-1:0] hist, hist_next;
            logic [PI-1:0] pht_raddr, pht_waddr, pht_waddr_q;
            logic [1:0]    cnt, cnt_rd, cnt_new, cnt_wr, cnt_q;
            logic          pht_we, pht_we_q, pht_clash;
            assign pht_raddr = pht_index(f1_pc[2 +: PI], hist_next);
            assign pht_waddr = clearing ? clear_cnt[PI-1:0]
                                        : pht_index(up.last_half[2 +: PI], up.meta.hist);
            assign pht_we    = clearing || (up.valid && up.is_cf && up.kind == sys_pkg::CF_BRANCH);
            always_comb begin
                case ({up.taken, up.meta.cnt})
                    3'b0_00: cnt_new = 2'b00;
                    default: cnt_new = up.taken ? up.meta.cnt + 2'd1 : up.meta.cnt - 2'd1;
                endcase
            end
            assign cnt_wr = clearing ? 2'b01 : cnt_new;
            ram #(.DEPTH(PHT_ENTRIES), .WIDTH(2)) u_pht (
                .clk, .raddr (pht_raddr), .rdata (cnt_rd),
                .we (pht_we), .waddr (pht_waddr), .wdata (cnt_wr)
            );
            always_ff @(posedge clk) begin
                pht_we_q    <= pht_we;
                pht_waddr_q <= pht_waddr;
                cnt_q       <= cnt_wr;
            end
            // f2_pc 和 hist 就是上个周期用来查表的那两个值
            assign pht_clash = pht_we_q && pht_waddr_q == pht_index(f2_pc[2 +: PI], hist);
            assign cnt       = pht_clash ? cnt_q : cnt_rd;      // 撞上了就用正在写的那个值

            // ── 全局历史：一猜就先记上；猜错时用指令带着的旧值恢复，再补上真实的结果 ──
            always_comb begin
                hist_next = hist;
                if (flush) begin
                    hist_next = hist;
                    if (up.valid && up.is_cf && up.kind == sys_pkg::CF_BRANCH)
                        hist_next = {hist[HW-2:0], up.taken};
                end else if (f2_fire && hit && rd_kind == sys_pkg::CF_BRANCH) begin
                    hist_next = {hist[HW-2:0], taken};
                end
            end
            always_ff @(posedge clk) hist <= rst ? '0 : hist_next;

            // ── 返回地址栈：猜到 call 就压入，猜到返回就弹出，满了从头覆盖。猜错时栈顶也恢复 ──
            logic [31:1]   stack [2**RW];
            logic [RW-1:0] sp, sp_base, sp_next;
            logic          is_call, is_ret;
            assign is_call = flush ? (up.valid && up.is_cf && up.kind == sys_pkg::CF_CALL)
                                   : (f2_fire && hit && rd_kind == sys_pkg::CF_CALL);
            assign is_ret  = flush ? (up.valid && up.is_cf && up.kind == sys_pkg::CF_RETURN)
                                   : (f2_fire && hit && rd_kind == sys_pkg::CF_RETURN);
            assign sp_base = flush ? up.meta.ras_ptr : sp;
            assign sp_next = is_call ? sp_base + 1'b1 : is_ret ? sp_base - 1'b1 : sp_base;
            always_ff @(posedge clk) begin
                sp <= rst ? '0 : sp_next;
                // 压入的是 call 后面那条指令的地址：最后一个半字再往后一个半字
                if (is_call)
                    stack[sp_next] <= flush ? up.link[31:1] : {f2_pc[31:2], rd_half};
            end

            assign taken  = hit && (rd_kind != sys_pkg::CF_BRANCH || cnt[1]);
            assign half   = rd_half;
            assign target = {(KIND == 3 && rd_kind == sys_pkg::CF_RETURN) ? stack[sp] : rd_target,
                             1'b0};
            assign meta   = {hist, sp, cnt};
        end
    endgenerate
endmodule
