// 练习 early 的参考答案：jal 在 D 段就改向。搜 early 能找到改过的三处
// 取指单元：F1 和 F2 两级，加上 D 段最前面的“切指令”。
//
//   F1  决定下一个周期取哪个字，把地址送给 I-cache 和预测器（纯组合逻辑，没有自己的寄存器）
//   F2  cache 的字、预测器的猜测都出来了；字到手、队列又有空位，就收进队列，F1 继续往前
//   队列  存放还没用掉的字。取指偶尔断一下，后面的级不会马上跟着断
//   D   从队头切出一条 16 位或 32 位的指令，展开成 32 位，交给译码器
//
// 前端只管沿着“猜的路”往下取。错了有 M 段来改向（flush）：队列清空，从新地址重来。
module fetch #(
    parameter logic [31:0] RESET_PC      = 32'h8000_0000,
    parameter bit          C_EXT         = 1'b1,
    parameter int          BPRED         = 3,
    parameter int          BTB_ENTRIES   = 256,
    parameter int          PHT_ENTRIES   = 1024,
    parameter int          IC_BYTES      = 4096,
    parameter int          IC_WAYS       = 2,
    parameter int          IC_LINE_BYTES = 16
) (
    input  logic                clk,
    input  logic                rst,
    // M 段要求改向
    input  logic                flush,
    input  logic [31:0]         flush_pc,
    input  sys_pkg::bp_update_t bp_up,
    input  logic                drained,            // X、M 段都是空的
    input  logic                inval,              // fence.i：作废 I-cache
    output logic                inval_done,
    // 交给 D 段的指令
    output logic                d_valid,
    output sys_pkg::fetched_t   d,
    input  logic                d_go,               // D 段这个周期收走了它
    output logic                waiting,            // 没有指令可给，因为 F2 还在等存储器
    // 总线
    output logic                a_valid,
    input  logic                a_ready,
    output logic [31:0]         a_addr,
    output logic [7:0]          a_len,
    input  logic                r_valid,
    output logic                r_ready,
    input  logic [31:0]         r_data,
    input  logic                r_err,
    input  logic                r_last,
    // 性能事件
    output logic                ev_access,
    output logic                ev_miss
);
    // ───────────────────────── F1：下一个字的地址 ─────────────────────────
    logic [31:0] f1_pc, f2_pc;
    logic        f2_valid, f2_fire;
    logic        bp_taken, bp_half;
    logic [31:0] bp_target;
    logic        d_turn;                            // 静态预测：D 段看到了要跳的指令（BPRED = 1）
    logic [31:0] d_turn_pc;

    always_comb begin
        if (flush)         f1_pc = flush_pc;
        else if (d_turn)   f1_pc = d_turn_pc;
        else if (!f2_fire) f1_pc = f2_pc;           // 字还没到，或者队列满了：同一个地址再来一次
        else if (bp_taken) f1_pc = bp_target;
        else               f1_pc = {f2_pc[31:2] + 30'd1, 2'b00};
    end

    // ───────────────────────── F2：字到手，收进队列 ─────────────────────────
    logic        rsp_valid, rsp_err, room;
    logic [31:0] rsp_data;
    assign f2_fire = f2_valid && rsp_valid && room;

    always_ff @(posedge clk) begin
        f2_pc <= rst ? RESET_PC : f1_pc;
        if (rst || flush || d_turn)  f2_valid <= 1'b1;
        else if (f2_fire && rsp_err) f2_valid <= 1'b0;      // 取指出错：再取没有意义，等 M 段改向
    end

    logic                early;                     // D 段发现一条 BTB 不知道的 jal
    sys_pkg::bp_update_t d_up;                      // 替它写的“猜错了”的记录，在这个文件的最后
    sys_pkg::bp_meta_t bp_meta;
    bpred #(.KIND(BPRED), .BTB_ENTRIES(BTB_ENTRIES), .PHT_ENTRIES(PHT_ENTRIES)) u_bpred (
        .clk, .rst, .f1_pc (f1_pc[31:1]), .f2_pc (f2_pc[31:1]), .f2_fire,
        .taken (bp_taken), .half (bp_half), .target (bp_target), .meta (bp_meta),
        .flush (flush || early), .up (early && !flush ? d_up : bp_up)
    );

    logic nonspec;
    icache #(.BYTES(IC_BYTES), .WAYS(IC_WAYS), .LINE_BYTES(IC_LINE_BYTES)) u_icache (
        .clk, .rst, .f1_pc (f1_pc[31:2]), .f2_valid, .f2_pc (f2_pc[31:2]), .f2_room (room),
        .nonspec,
        .rsp_valid, .rsp_data, .rsp_err, .inval, .inval_done,
        .a_valid, .a_ready, .a_addr, .a_len, .r_valid, .r_ready, .r_data, .r_err, .r_last,
        .ev_miss
    );
    assign ev_access = f2_fire;

    // ───────────────────────── 队列 ─────────────────────────
    typedef struct packed {
        logic [31:0]       word;
        logic              err;                     // 取这个字时总线报错
        logic              taken;                   // 预测：字里有一条会跳走的指令，
        logic              half;                    //   它结束在这个半字，
        logic [31:0]       target;                  //   跳到这里。它后面的半字不要用
        sys_pkg::bp_meta_t meta;
    } entry_t;
    entry_t q0, q1, q_new;                          // 队头两项，要进队的一项
    localparam int EW = $bits(q0);
    // 环形缓冲：内容放进去就不再动，进队出队只改指针。D 段这个周期走不走，
    // 要等 D-cache 比较完 tag 才知道；如果出队时要把后面几项往前移，
    // 这个很晚才到的信号就得去管几百个触发器。
    // Yosys 读不对“结构体的数组”（不报错，悄悄把每个元素当成 1 位），
    // 所以数组里放一般的位，用时再倒进结构体
    logic [EW-1:0] q [4];
    logic [1:0]    wptr, rptr;                      // 下一个写哪里；队头在哪里
    logic [2:0]    count;
    logic [1:0]    pop;                             // 这个周期用掉几个字：0、1 或 2

    assign q0   = q[rptr];
    assign q1   = q[rptr + 2'd1];
    assign room = !count[2];                        // 只看寄存器，不看 D 段这个周期收不收
    always_comb begin
        q_new.word   = rsp_data;
        q_new.err    = rsp_err;
        q_new.taken  = bp_taken;
        q_new.half   = bp_half;
        q_new.target = bp_target;
        q_new.meta   = bp_meta;
    end
    always_ff @(posedge clk) begin
        if (f2_fire) q[wptr] <= q_new;
        if (rst || flush || d_turn) begin
            wptr  <= 2'd0;
            rptr  <= 2'd0;
            count <= 3'd0;
        end else begin
            wptr  <= wptr + {1'b0, f2_fire};
            rptr  <= rptr + pop;
            count <= count - {1'b0, pop} + {2'b0, f2_fire};
        end
    end

    // ───────────────────────── D：从队头切出一条指令 ─────────────────────────
    // d_pc 是这条指令的地址；d_pc[1] 说明它从队头那个字的前半还是后半开始
    logic [31:0] d_pc, d_next, d_seq;
    logic        at_half, is32, straddle, taken_here;
    logic [15:0] lo, hi;
    assign at_half = C_EXT && d_pc[1];
    assign lo      = at_half ? q0.word[31:16] : q0.word[15:0];
    assign hi      = at_half ? q1.word[15:0] : q0.word[31:16];
    assign is32    = !C_EXT || (lo[1:0] == 2'b11);
    assign straddle = at_half && is32;              // 后半条在下一个字里

    // 预测说分支到这里就结束了，可这才是半条 32 位指令：表里的记录是旧的。后半条已经取到别处去了，
    // 这条拼不出来。让它带着 replay 走到 M 段，在那里抹掉记录、从它自己开始重取
    logic replay;
    assign replay = is32 && q0.taken && q0.half == at_half && !q0.err;

    assign d_valid    = (count >= 3'd2) || (count == 3'd1 && (!straddle || q0.err || replay));
    assign d_seq      = d_pc + (is32 ? 32'd4 : 32'd2);
    assign taken_here = straddle ? (q1.taken && !q1.half)
                                 : (q0.taken && q0.half == (at_half || is32));

    logic [31:0] insn, insn_c;
    logic        bad_c, fault;
    generate
        if (C_EXT) begin : g_rvc
            rvc u_rvc (.c (lo), .insn (insn_c), .bad (bad_c));
        end else begin : g_no_rvc
            assign insn_c = 32'd0;
            assign bad_c  = 1'b0;
        end
    endgenerate

    assign insn  = is32 ? {hi, lo} : insn_c;
    assign fault = q0.err || (straddle && q1.err && !replay);

    always_comb begin
        d.pc        = d_pc;
        d.raw       = is32 ? {hi, lo} : {16'b0, lo};
        d.insn      = insn;
        d.is32      = is32;
        d.bad_c     = !is32 && bad_c;
        d.fault     = fault;
        d.fault_hi  = !q0.err;
        d.replay    = replay;
        d.pred_next = d_next;
        d.meta      = straddle ? q1.meta : q0.meta;    // 分支记在它最后半个字名下，现场也用那个字的
    end

    // 静态预测：这时指令已经看得见了，自己算目标
    logic [31:0] turn_imm;
    logic        turn;
    generate
        if (BPRED == 1) begin : g_static
            logic is_jal, is_branch;
            assign is_jal    = insn[6:0] == sys_pkg::OP_JAL;
            assign is_branch = insn[6:0] == sys_pkg::OP_BRANCH;
            assign turn      = !fault && (is_jal || (is_branch && insn[31]));
            assign turn_imm  = is_jal ? {{12{insn[31]}}, insn[19:12], insn[20], insn[30:21], 1'b0}
                                      : {{20{insn[31]}}, insn[7], insn[30:25], insn[11:8], 1'b0};
        end else begin : g_no_static
            // early：前端没有猜到它会跳，它却是一条 jal
            assign turn     = (BPRED >= 2) && !fault && !replay && !taken_here
                              && insn[6:0] == sys_pkg::OP_JAL;
            assign turn_imm = {{12{insn[31]}}, insn[19:12], insn[20], insn[30:21], 1'b0};
        end
    endgenerate
    assign d_turn_pc = d_pc + turn_imm;
    assign d_turn    = turn && d_go;

    // early：借用 M 段猜错时的那条路，历史、栈顶、BTB 一次都照顾到。同一个周期里，
    // M 段要是正好有一条猜对的分支，它的计数器这次就不更新了：只影响快慢，不影响对错
    assign early = (BPRED >= 2) && d_turn;
    always_comb begin
        d_up.valid     = 1'b1;
        d_up.is_cf     = 1'b1;
        d_up.kind      = (insn[11:7] == 5'd1 || insn[11:7] == 5'd5) ? sys_pkg::CF_CALL
                                                                    : sys_pkg::CF_JUMP;
        d_up.taken     = 1'b1;
        d_up.wrong     = 1'b1;                      // 于是写进 BTB
        d_up.last_half = d_pc + {30'b0, is32, 1'b0};
        d_up.target    = d_turn_pc;
        d_up.link      = d_seq;
        d_up.meta      = d.meta;                    // 于是历史和栈顶退回到它自己的那一刻
    end

    assign d_next = turn ? d_turn_pc : !taken_here ? d_seq : straddle ? q1.target : q0.target;
    always_comb begin
        pop = 2'd0;
        if (d_go) begin
            if (straddle && taken_here)                                 pop = 2'd2;
            else if (straddle || is32 || at_half || taken_here || q0.err) pop = 2'd1;
        end
    end
    always_ff @(posedge clk) begin
        if (rst)        d_pc <= RESET_PC;
        else if (flush) d_pc <= flush_pc;
        else if (d_go)  d_pc <= d_next;
    end

    // 设备区里不许试探着取指。什么时候能确定 F2 等着的这个字一定要执行？
    // 前面的指令全都做完了，而 D 段还交不出一条完整的指令：
    //   要么队列空着；要么队列里只有一条 32 位指令的前一半，后一半就在这个字里
    assign nonspec = drained && !d_valid;
    assign waiting = f2_valid && !rsp_valid;
endmodule
