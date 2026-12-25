// 功能覆盖：随机程序真的走到过那些“刁钻的情形”吗，各多少次？
//
// 只在覆盖率版本里编译（make cover），用 bind 挂到 core_sys 上，核本身一个字都不用改。
// 每种情形写成两行：先是 “//:: 名字”，然后是它的条件 c[编号] = …;
// flow.py 从这个文件里把名字读出来，所以名字和条件不会对错。
// 需要 I-cache、D-cache、M 扩展、BPRED >= 2 都打开（不然有些模块根本不存在）。
module cover_sys (
    input logic clk,
    input logic rst
);
    localparam int N = 72;
    int unsigned cnt [N] /* verilator public_flat_rd */;
    logic [N-1:0] c;

    // ───────────────── 为了写条件方便，先给要看的信号起个短名字 ─────────────────
    // M 段的指令
    logic        irq, exc, fetch_exc, commit, wrong, m_new;
    logic        lsu, load, store, atomic, is_cf, is_div, is32;
    logic [31:0] pc, seq, next_pc, pred_next, addr, src1, src2;
    assign irq       = core_sys.take_irq;
    assign exc       = core_sys.trap && !core_sys.take_irq;
    assign commit    = core_sys.commit;
    assign wrong     = core_sys.wrong;
    assign m_new     = core_sys.m_new;
    assign lsu       = core_sys.lsu_active;
    assign load      = core_sys.m.ctrl.load;
    assign store     = core_sys.m.ctrl.store;
    assign atomic    = core_sys.m.ctrl.atomic;
    assign is_cf     = core_sys.is_cf;
    assign is_div    = core_sys.m.ctrl.muldiv && core_sys.m.ctrl.funct3[2];
    assign is32      = core_sys.m.is32;
    assign fetch_exc = exc && core_sys.m.exc && core_sys.m.cause == sys_pkg::EXC_FETCH;
    assign pc        = core_sys.m.pc;
    assign seq       = pc + (is32 ? 32'd4 : 32'd2);
    assign next_pc   = core_sys.m.next_pc;
    assign pred_next = core_sys.m.pred_next;
    assign addr      = core_sys.m.addr;
    assign src1      = core_sys.m.rs1_data;
    assign src2      = core_sys.m.rs2_data;

    logic straddle, is_ret, is_wfi, writes_irq_csr;
    assign straddle = is32 && pc[1];
    assign is_ret   = is_cf && core_sys.m.kind == sys_pkg::CF_RETURN;
    assign is_wfi   = core_sys.m.ctrl.sys == sys_pkg::SYS_WFI;
    logic [11:0] csr_num;
    assign csr_num        = core_sys.m.raw[31:20];
    assign writes_irq_csr = core_sys.csr_commit && core_sys.csr_writes
                            && (csr_num == 12'h300 || csr_num == 12'h304);

    // 队列里只有一条 uncached 指令的前半条，流水线空着，后半条还在路上
    logic half_wait, p_haltreq;
    assign half_wait = core_sys.drained && core_sys.u_fetch.count == 3'd1 && !core_sys.d_valid
                       && !core_sys.u_fetch.d_pc[31];
    always_ff @(posedge clk) p_haltreq <= core_sys.dbg_haltreq;

    // 各单元在忙什么
    logic md_busy, ic_busy, ic_fwd, ic_hit, wb_busy;
    assign md_busy = core_sys.g_muldiv.u_muldiv.busy && !core_sys.g_muldiv.u_muldiv.done;
    assign ic_busy = core_sys.u_fetch.u_icache.state == core_sys.u_fetch.u_icache.DATA;
    assign ic_fwd  = core_sys.u_fetch.u_icache.fwd;
    assign ic_hit  = core_sys.u_fetch.u_icache.hit;
    assign wb_busy = !core_sys.u_lsu.u_dcache.wb_idle;

    logic f2_valid, q_room, ic_look_ok;
    assign f2_valid   = core_sys.u_fetch.f2_valid;
    assign q_room     = core_sys.u_fetch.room;
    assign ic_look_ok = core_sys.u_fetch.u_icache.look_ok;

    logic       dc_ready, dc_fill, dc_copy, dc_blocked, fill_beat, sc_ok, sc_resv, is_sc;
    logic [1:0] fill_no, copy_no, want_no;                          // 行内的第几个字
    assign dc_ready   = core_sys.u_lsu.u_dcache.state == core_sys.u_lsu.u_dcache.READY;
    assign dc_fill    = core_sys.u_lsu.u_dcache.fill;
    assign dc_copy    = core_sys.u_lsu.u_dcache.copy_start;
    assign dc_blocked = core_sys.u_lsu.u_dcache.miss && wb_busy;    // miss 了，可是写缓冲还没有空
    assign fill_beat  = core_sys.u_lsu.u_dcache.fill_beat;
    assign fill_no    = 2'(core_sys.u_lsu.u_dcache.beat);
    assign copy_no    = 2'(core_sys.u_lsu.u_dcache.copy_word);
    assign want_no    = 2'(core_sys.u_lsu.u_dcache.word);
    assign is_sc      = core_sys.u_lsu.is_sc;
    assign sc_ok      = core_sys.u_lsu.sc_ok;
    assign sc_resv    = core_sys.u_lsu.resv_valid;

    // X 段等操作数、forwarding
    logic use_wait, x_go, from_m1, from_m2, w_to_1, w_to_2, uses1, uses2;
    assign use_wait = core_sys.use_wait;
    assign x_go     = core_sys.x_go;
    assign from_m1  = core_sys.from_m1;
    assign from_m2  = core_sys.from_m2;
    assign w_to_1   = core_sys.w_we && core_sys.w_rd == core_sys.x.rs1;
    assign w_to_2   = core_sys.w_we && core_sys.w_rd == core_sys.x.rs2;
    assign uses1    = core_sys.x.ctrl.uses_rs1;
    assign uses2    = core_sys.x.ctrl.uses_rs2;

    // ───────────────── 前一条指令是什么：有些情形说的是“紧跟在……之后” ─────────────────
    localparam int LINE = 4;                                        // 判断“同一行”用的行长，16 字节
    logic        p_mret, p_csr, p_store_miss, p_store, p_fault, p_div, p_irq, miss_seen;
    logic [31:0] p_addr, evicted;
    logic        evict_live;                                        // 换出的那一行还在写缓冲里
    logic [7:0]  wfi_wait;                                          // wfi 已经等了几个周期
    always_ff @(posedge clk) begin
        p_irq <= core_sys.irq_take;
        if (commit) p_div <= is_div;
        if (rst || !(core_sys.m_live && is_wfi)) wfi_wait <= '0;
        else if (wfi_wait != '1)                 wfi_wait <= wfi_wait + 1'b1;
        if (rst) begin
            {p_mret, p_csr, p_store_miss, p_store, p_fault, miss_seen, evict_live} <= '0;
        end else begin
            if (dc_fill) miss_seen <= 1'b1;
            if (core_sys.m.valid && core_sys.m_done) begin
                p_mret       <= core_sys.mret;
                p_csr        <= writes_irq_csr;
                p_store      <= commit && store && addr[31];
                p_store_miss <= commit && store && miss_seen;
                p_fault      <= lsu && core_sys.lsu_fault && addr[31];
                p_addr       <= addr;
                miss_seen    <= 1'b0;
            end
            if (dc_copy && dc_ready) begin
                evict_live <= 1'b1;
                evicted    <= 32'({core_sys.u_lsu.u_dcache.start_tag, core_sys.u_lsu.u_dcache.set})
                              << (32 - core_sys.u_lsu.u_dcache.TW - core_sys.u_lsu.u_dcache.SW);
            end else if (!wb_busy && dc_ready) evict_live <= 1'b0;
        end
    end
    logic load_now, same_line;
    assign load_now  = m_new && lsu && load && addr[31];
    assign same_line = addr[31:LINE] == p_addr[31:LINE];

    always_comb begin
        c = '0;
        // ───────────────── 中断与异常 ─────────────────
        //:: 中断请求到来时，除法正算到一半（要等它算完）
        c[0]  = core_sys.irq_take && !p_irq && md_busy;
        //:: 中断来时，I-cache 正在 refill
        c[1]  = irq && ic_busy;
        //:: 中断来时，写缓冲里还有东西
        c[2]  = irq && wb_busy;
        //:: 中断顶掉的恰好是一条猜错的分支
        c[3]  = irq && next_pc != pred_next;
        //:: 中断顶掉的是跨两个字的指令
        c[4]  = irq && straddle;
        //:: 中断顶掉的是访存指令
        c[5]  = irq && (load || store || atomic);
        //:: 中断顶掉一条刚算完的除法
        c[6]  = irq && is_div;
        //:: mret 之后立刻又是中断
        c[7]  = irq && p_mret;
        //:: 刚写完 mstatus / mie 就响应中断
        c[8]  = irq && p_csr;
        //:: 在 U 态响应中断
        c[9]  = irq && core_sys.priv == sys_pkg::PRIV_U;
        //:: 异常时，后面的除法正算到一半
        c[10] = exc && md_busy;
        //:: 异常时，取指的 burst 正在中间
        c[11] = exc && ic_busy;
        //:: load 读到不存在的地址
        c[12] = exc && load && core_sys.lsu_cause == sys_pkg::EXC_LOAD_FAULT;
        //:: store 写到不存在的地址
        c[13] = exc && store && core_sys.lsu_cause == sys_pkg::EXC_STORE_FAULT;
        //:: 原子操作出错
        c[14] = exc && atomic && core_sys.lsu_fault;
        //:: 取指出错，在第一个半字
        c[15] = fetch_exc && addr == pc;
        //:: 取指出错，在第二个半字
        c[16] = fetch_exc && addr != pc;
        //:: wfi 等了 20 个周期以上
        c[17] = wfi_wait == 8'd20;
        //:: 两个打开的中断同时在请求
        c[61] = irq && $countones(core_sys.u_csr.active) > 1;
        //:: 执行到 wfi 时，中断已经在请求了
        c[62] = m_new && is_wfi && core_sys.irq_take;
        //:: 中断顶掉一条自定义指令（它不许留下任何痕迹）
        c[63] = irq && core_sys.m.ctrl.custom;
        //:: handler 的第一条指令就把中断请求撤掉
        c[64] = core_sys.intr_mark && core_sys.log_it && store && !addr[31];

        // ───────────────── 取指与预测 ─────────────────
        //:: 指令跨两个字
        c[18] = commit && straddle;
        //:: 指令跨两行
        c[19] = commit && straddle && pc[LINE-1:1] == '1;
        //:: 改向时，旧路径上的 refill 还没完
        c[20] = core_sys.flush && ic_busy;
        //:: 取指队列满，F2 被挡住
        c[21] = !q_room && f2_valid && (ic_hit || ic_fwd);
        //:: 猜不跳，结果跳了
        c[22] = wrong && is_cf && core_sys.m.taken && pred_next == seq;
        //:: 猜跳，结果没跳
        c[23] = wrong && is_cf && !core_sys.m.taken;
        //:: 猜跳也跳了，目标不对
        c[24] = wrong && is_cf && core_sys.m.taken && pred_next != seq;
        //:: BTB 把一条普通指令当成了分支
        c[25] = wrong && !is_cf;
        //:: BTB 的记录指到了指令中间
        c[26] = m_new && core_sys.m.replay;
        //:: 函数返回猜对
        c[27] = core_sys.bp_up.valid && is_ret && !wrong;
        //:: 函数返回猜错
        c[28] = wrong && is_ret;
        //:: refill 的字直接转给取指
        c[29] = ic_fwd && !ic_hit && q_room;
        //:: refill 期间别的行照样命中
        c[30] = ic_hit && ic_busy;
        //:: I-cache：读写撞上同一个地址，重查
        c[31] = f2_valid && !ic_look_ok && !ic_fwd;
        //:: 不经过 cache 的取指
        c[32] = core_sys.u_fetch.u_icache.start && core_sys.u_fetch.u_icache.single;

        // ───────────────── 在 uncached 区里执行 ─────────────────
        //:: 一条指令跨两个字，要分两次去取
        c[65] = commit && straddle && !pc[31];
        //:: 只等后半条的时候，中断来了
        c[66] = half_wait && core_sys.irq_take && !p_irq;
        //:: 只等后半条的时候，调试器要它停下
        c[67] = half_wait && core_sys.dbg_haltreq && !p_haltreq;
        //:: 后半条取回来是访问错误
        c[68] = fetch_exc && !addr[31] && addr != pc;
        //:: 从 cache 区跳进来
        c[69] = commit && is_cf && core_sys.m.taken && pc[31] && !next_pc[31];
        //:: 跳回 cache 区
        c[70] = commit && is_cf && core_sys.m.taken && !pc[31] && next_pc[31];
        //:: BTB 的旧记录指到了指令中间
        c[71] = m_new && core_sys.m.replay && !pc[31];

        // ───────────────── D-cache ─────────────────
        //:: store miss 之后紧跟着读同一行
        c[33] = load_now && p_store_miss && same_line;
        //:: store 之后紧跟着读同一个字，重查
        c[34] = lsu && load && core_sys.u_lsu.u_dcache.cached && dc_ready && p_store
                && !core_sys.u_lsu.u_dcache.look_ok;
        //:: miss 时换出一条脏行
        c[35] = dc_fill && dc_copy;
        //:: 刚抄走一个字，refill 就来覆盖它
        c[36] = fill_beat && core_sys.u_lsu.u_dcache.copy_push && copy_no == fill_no;
        //:: 又 miss 了，上一条脏行还没写完
        c[37] = dc_blocked;
        //:: miss 的正是还堵在写缓冲里的那一行
        c[38] = dc_blocked && evict_live && addr[31:LINE] == evicted[31:LINE];
        //:: 原子操作 miss
        c[39] = dc_fill && atomic;
        //:: 原子操作 miss，还要换出脏行
        c[40] = dc_fill && atomic && dc_copy;
        //:: sc 成功
        c[41] = commit && is_sc && sc_ok;
        //:: sc 失败：地址和预约的不同
        c[42] = commit && is_sc && !sc_ok && sc_resv;
        //:: sc 失败：没有预约
        c[43] = commit && is_sc && !sc_resv;
        //:: fence.i 时有脏行要写回
        c[44] = dc_copy && !dc_ready;
        //:: fence.i 要作废 I-cache 时，它正在 refill
        c[45] = core_sys.sync == core_sys.SYNC_INSN && ic_busy;
        //:: 要的字是 refill 的最后一个
        c[46] = fill_beat && core_sys.u_lsu.u_dcache.r_last && want_no == fill_no;
        //:: 访存出错之后紧跟着又访存
        c[47] = m_new && lsu && p_fault;
        //:: 读写设备
        c[48] = commit && lsu && !addr[31];

        // ───────────────── 流水线 ─────────────────
        //:: 取数之后马上使用
        c[49] = use_wait && load && core_sys.m_first;
        //:: 取数 miss，后面等着用它
        c[50] = use_wait && load && !core_sys.m_first;
        //:: 乘法之后马上使用
        c[51] = use_wait && core_sys.m.ctrl.muldiv;
        //:: 读 CSR 之后马上使用
        c[52] = use_wait && core_sys.m.ctrl.csr;
        //:: 原子操作之后马上使用
        c[53] = use_wait && atomic;
        //:: 两个操作数分别来自 M 和 W
        c[54] = x_go && uses1 && uses2 && from_m1 && w_to_2 && !from_m2;
        //:: M 和 W 都要写同一个寄存器
        c[55] = x_go && uses1 && from_m1 && w_to_1;
        //:: X 等待时，产生操作数的指令走掉了
        c[56] = core_sys.x.valid && !x_go && !core_sys.flush && uses1 && w_to_1 && !from_m1
                && core_sys.w_data != core_sys.x.rs1_data;
        //:: 除法后面紧跟除法
        c[57] = commit && is_div && p_div;
        //:: 除以 0
        c[58] = commit && is_div && src2 == 32'd0;
        //:: -2^31 除以 -1
        c[59] = commit && is_div && !core_sys.m.ctrl.funct3[0] && src1 == 32'h8000_0000
                && src2 == '1;
        //:: 改向时 M 段的 load / store 自己还没做完
        c[60] = wrong && !core_sys.m_done;
    end

    initial for (int i = 0; i < N; i++) cnt[i] = 0;
    always_ff @(posedge clk)
        if (!rst) for (int i = 0; i < N; i++) if (c[i]) cnt[i] <= cnt[i] + 1;
endmodule

bind core_sys cover_sys u_cover (.clk, .rst);
