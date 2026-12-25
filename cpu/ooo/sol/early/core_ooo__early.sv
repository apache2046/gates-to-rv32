// 乱序执行的 RV32IM 处理器。按程序的次序进来，按程序的次序出去，中间谁准备好谁先走。
//   IF   一次取两条，先放进取指队列，和双发射一样
//   DI   派遣：译码，在 ROB 的末尾占一项，查重命名表拿操作数，放进 reservation station 或 load / store 队列
//   EX   操作数齐了就开始算。算完把结果广播到总线上：谁在等，谁就抄下来；ROB 里也记一份
//   CM   提交：ROB 里最老的一条算完了，才写寄存器堆、写存储器、引发异常。到这一刻，它才算真的发生过
// 译码、ALU、乘除、CSR、分支预测都是双发射那颗核里原来的模块；重命名表、reservation station、访存队列各是一个新模块。
// 这个文件里是 ROB，和围着它转的三件事：派遣、完成、提交
module core_ooo #(
    parameter logic [31:0] RESET_PC     = 32'h0000_0000,
    parameter logic [31:0] RAM_BYTES    = 32'h0001_0000,           // 内存从 RESET_PC 开始，有这么大
    parameter bit          EBREAK_HALTS = (RESET_PC == 32'd0),     // 小地图用 ebreak 停机
    parameter int          WIDTH        = 2,                       // 每个周期最多派遣、提交几条，也是 ALU 的个数：1 或 2
    parameter int          ROB          = 16,                      // 最多有几条指令在路上，2 的幂，最多 64
    parameter int          RS           = 8,                       // 整数的 reservation station 有几格
    parameter int          LSQ          = 8,                       // load / store 队列有几格，2 的幂，最多 16
    parameter int          IQ_DEPTH     = 4,
    parameter int          BTB_ENTRIES  = 64,
    parameter int          MDRS         = 2                        // 乘除的 reservation station 有几格
) (
    input  logic        clk,
    input  logic        rst,
    // 取指口：一次给出 8 字节对齐的两条指令
    output logic [31:0] imem_addr,
    input  logic [63:0] imem_rdata,
    // 访存口：请求和回信分开。请求被收下（ready）的那个周期，写就生效了；读的回信什么时候来不一定，先后也不一定，靠 id 认
    output logic        dreq_valid,
    output logic        dreq_we,
    output logic [31:0] dreq_addr,
    output logic [31:0] dreq_wdata,
    output logic [3:0]  dreq_wstrb,
    output logic [3:0]  dreq_id,
    input  logic        dreq_ready,
    input  logic        dresp_valid,
    input  logic [3:0]  dresp_id,
    input  logic [31:0] dresp_data,
    // 中断和时间
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    input  logic [63:0] mtime,
    // 状态
    output logic        halt,
    output logic        illegal,
    // 退休口：一个周期最多两条，ret0 是老的那条
    output rv_pkg::retire_t ret0,
    output rv_pkg::retire_t ret1,
    // 性能计数（只给测试台看）
    output perf_t perf
);
    localparam int IDW   = $clog2(ROB);
    localparam int BUSES = 4;                                       // 结果总线：两个 ALU、取数、乘除，各用各的，不用抢

    logic        flush;                                             // 提交时发现后面的都不该执行：清空，从 flush_pc 重新开始
    logic [31:0] flush_pc;
    logic        stopped;                                           // ebreak 停机了

    // 提前改道：EX 段一发现猜错，取指马上转到对的路上，不等分支提交。派遣还是要等它提交，把错路上的清空以后才能继续
    logic        early, ahead, front;                               // 这个周期改道；已经改过道了；取指这一头也要清空
    logic [5:0]  early_id, new_id;
    logic [31:0] early_pc;

    // ───────────────────────── IF ─────────────────────────
    logic [31:0]                   pc, block, guess0, guess1;
    logic                          room, fetch, v0, v1, fault, unused;
    logic [1:0]                    take, push, pop;
    fetch_t                        f0, f1, q0, q1;
    logic [$clog2(IQ_DEPTH+1)-1:0] count;
    assign block     = {pc[31:3], 3'b000};
    assign imem_addr = block;
    assign fetch     = room && !stopped;
    assign fault     = !((block - RESET_PC) < RAM_BYTES);
    assign unused    = &{1'b0, pc[1:0]};

    logic        up_valid, up_taken;
    logic [31:0] up_pc, up_target;
    btb #(.ENTRIES (BTB_ENTRIES / 2)) u_btb0 (
        .clk, .rst, .block, .take (take[0]), .target (guess0), .up_valid (up_valid && !up_pc[2]), .up_block (up_pc), .up_taken, .up_target
    );
    btb #(.ENTRIES (BTB_ENTRIES / 2)) u_btb1 (
        .clk, .rst, .block, .take (take[1]), .target (guess1), .up_valid (up_valid && up_pc[2]),  .up_block (up_pc), .up_taken, .up_target
    );
    assign v0 = !pc[2];
    assign v1 = !(v0 && take[0]);
    assign f0 = {block,         imem_rdata[31:0],  take[0] ? guess0 : block + 32'd4, fault};
    assign f1 = {block + 32'd4, imem_rdata[63:32], take[1] ? guess1 : block + 32'd8, fault};
    always_ff @(posedge clk) begin
        if (rst)        pc <= RESET_PC;
        else if (front) pc <= flush ? flush_pc : early_pc;
        else if (fetch) pc <= v1 ? f1.pred_next : f0.pred_next;
    end
    assign push = !fetch ? 2'd0 : (v0 && v1) ? 2'd2 : 2'd1;
    iqueue #(.W ($bits(f0)), .DEPTH (IQ_DEPTH)) u_iq (
        .clk, .rst (rst || front), .push, .in0 (v0 ? f0 : f1), .in1 (f1), .pop, .count, .out0 (q0), .out1 (q1), .room
    );

    // ───────────────────────── ROB：一个环，每一项一条指令，按程序的次序排 ─────────────────────────
    logic [6:0]              used;                                  // 里面有几条
    logic [5:0]              head, head1, tail, tail1;              // 最老的两条；最后面的两个空位
    logic [ROB-1:0]          rob_done;                              // 算完了
    logic [ROB-1:0]          rob_we;                                // 要写寄存器，写哪一个，写什么
    logic [ROB-1:0][4:0]     rob_rd;
    logic [ROB-1:0][31:0]    rob_val;
    logic [ROB-1:0][31:0]    rob_pc, rob_npc;                       // 它的地址；真正的下一条的地址
    logic [ROB-1:0]          rob_wrong;                             // 取指时猜错了下一条
    logic [ROB-1:0]          rob_cf, rob_taken;                     // 是分支或跳转；跳了
    logic [ROB-1:0]          rob_mem, rob_st, rob_halt;             // 访存指令；存数；停机的 ebreak
    // 几个结构体是从双发射那里借来的，这里用不到其中的每一位
    // verilator lint_off UNUSEDSIGNAL
    sys_t                    s0, s1;                                // 最老的两条的 CSR、mret、异常
    // verilator lint_on UNUSEDSIGNAL
    logic [ROB-1:0][$bits(s0)-1:0] rob_sys;
    logic [IDW-1:0]          h0, h1, t0, t1;

    assign head1 = (head + 6'd1) & 6'(ROB - 1);
    assign tail  = (head + used[5:0]) & 6'(ROB - 1);
    assign tail1 = (tail + 6'd1) & 6'(ROB - 1);
    assign h0 = head[IDW-1:0];
    assign h1 = head1[IDW-1:0];
    assign t0 = tail[IDW-1:0];
    assign t1 = tail1[IDW-1:0];

    // 结果总线
    logic [BUSES-1:0]        cdb_v;
    logic [BUSES-1:0][5:0]   cdb_id;
    logic [BUSES-1:0][31:0]  cdb_val;

    // ───────────────────────── DI：派遣 ─────────────────────────
    id_ex_t     d0, d1;
    // verilator lint_off UNUSEDSIGNAL
    pick_t      p0, p1;
    // verilator lint_on UNUSEDSIGNAL
    logic       disp0, disp1, draining, same, room0, room1;
    logic [1:0] rs_free, md_free, lsq_free, free0, free1;
    id_slot #(.EBREAK_HALTS (EBREAK_HALTS)) u_id0 (.valid (count != 0), .f (q0), .d (d0), .p (p0));
    id_slot #(.EBREAK_HALTS (EBREAK_HALTS)) u_id1 (.valid (count > 1),  .f (q1), .d (d1), .p (p1));

    // 去哪里等：访存指令去 LSQ，乘除去自己的 station，别的都去整数的 station。那里和 ROB 都要有空位
    assign same  = p0.mem == p1.mem && p0.muldiv == p1.muldiv;
    assign free0 = p0.mem ? lsq_free : p0.muldiv ? md_free : rs_free;
    assign free1 = p1.mem ? lsq_free : p1.muldiv ? md_free : rs_free;
    assign room0 = free0 != 2'd0;
    assign room1 = same ? free1 == 2'd2 : free1 != 2'd0;
    // 按次序派遣：前一条走不了，后一条也不走。CSR、mret、停机要等前面的全部提交，它自己提交以前后面的也不许进来
    assign disp0 = p0.valid && !flush && !ahead && !early && !stopped && !draining && int'(used) < ROB && room0 && (!p0.alone || used == 7'd0);
    assign disp1 = disp0 && p1.valid && WIDTH == 2 && int'(used) < ROB - 1 && room1 && !p0.alone && !p1.alone;
    assign pop   = {1'b0, disp0} + {1'b0, disp1};

    // ── 四个操作数各在哪里 ──
    logic [3:0]       uses, busy, op_rdy;
    logic [3:0][4:0]  id_rs;
    logic [3:0][5:0]  who, op_tag;
    logic [3:0][31:0] rf, op_val;
    logic             go0, go1;                                     // 提交了第一条 / 第二条
    logic [1:0]       cm_we;
    logic [31:0]      cm_val0;
    assign uses  = {p1.uses_rs2, p1.uses_rs1, p0.uses_rs2, p0.uses_rs1};
    assign id_rs = {p1.rs2, p1.rs1, p0.rs2, p0.rs1};

    rat u_rat (
        .clk, .rst (rst || flush),
        .set ({disp1 && p1.we, disp0 && p0.we}), .set_rd ({p1.rd, p0.rd}), .set_id ({tail1, tail}),
        .clr (cm_we), .clr_rd ({rob_rd[h1], rob_rd[h0]}), .clr_id ({head1, head}),
        .rs (id_rs), .busy, .id (who)
    );
    regfile2 #(.READS (4), .WRITES (2)) u_regs (
        .clk, .we (cm_we), .waddr ({rob_rd[h1], rob_rd[h0]}), .wdata ({rob_val[h1], cm_val0}), .raddr (id_rs), .rdata (rf)
    );
    always_comb begin
        for (int k = 0; k < 4; k++) begin
            op_rdy[k] = 1'b1;                                       // 平常的情形：最新的值就在寄存器堆里
            op_tag[k] = who[k];
            op_val[k] = rf[k];
            if (busy[k]) begin                                      // 在 ROB 里：算完了就拿走，没算完就记下等谁
                op_rdy[k] = rob_done[IDW'(who[k])];
                op_val[k] = rob_val[IDW'(who[k])];
                for (int b = 0; b < BUSES; b++)                     // 正好这个周期算完：从总线上拿
                    if (cdb_v[b] && cdb_id[b] == who[k]) begin
                        op_rdy[k] = 1'b1;
                        op_val[k] = cdb_val[b];
                    end
            end
            if (k >= 2 && p0.we && p0.rd == id_rs[k]) begin         // 同一个周期里，前一条就要写它
                op_rdy[k] = 1'b0;
                op_tag[k] = tail;
            end
            if (!uses[k]) op_rdy[k] = 1'b1;
        end
    end

    // ───────────────────────── EX：整数 ─────────────────────────
    localparam int XW = $bits(d0);
    logic [WIDTH-1:0]         alu_go;
    logic [WIDTH-1:0][XW-1:0] alu_x;
    logic [WIDTH-1:0][5:0]    alu_id;
    logic [WIDTH-1:0][31:0]   alu_a, alu_b;
    rs #(.N (RS), .PICKS (WIDTH), .BUSES (BUSES), .ROB (ROB), .INORDER (1'b0), .W (XW)) u_rs (
        .clk, .rst (rst || flush), .head,
        .put ({disp1 && !p1.mem && !p1.muldiv, disp0 && !p0.mem && !p0.muldiv}), .in_x ({d1, d0}), .in_id ({tail1, tail}),
        .in_rdy (op_rdy), .in_tag (op_tag), .in_val (op_val), .free (rs_free), .cdb_v, .cdb_id, .cdb_val,
        .accept (1'b1), .go (alu_go), .out_x (alu_x), .out_id (alu_id), .out_a (alu_a), .out_b (alu_b)
    );

    // WIDTH = 1 时第二个 ALU 的输入恒为 0，综合时会整个去掉
    logic [1:0]         x_go;
    logic [1:0][XW-1:0] x_x;
    logic [1:0][5:0]    x_id;
    logic [1:0][31:0]   x_a, x_b;
    assign x_go = 2'(alu_go);
    assign x_x  = (2 * XW)'(alu_x);
    assign x_id = 12'(alu_id);
    assign x_a  = 64'(alu_a);
    assign x_b  = 64'(alu_b);

    id_ex_t      e0, e1;
    // verilator lint_off UNUSEDSIGNAL
    ex_mem_t     y0, y1;
    // verilator lint_on UNUSEDSIGNAL
    logic        cf0, cf1, taken0, taken1, wrong0, wrong1;
    logic [31:0] next0, next1;
    always_comb begin
        e0       = x_x[0];
        e1       = x_x[1];
        e0.valid = x_go[0];
        e1.valid = x_go[1];
    end
    ex_slot u_alu0 (.x (e0), .rs1_data (x_a[0]), .rs2_data (x_b[0]), .y (y0), .cf (cf0), .taken (taken0), .next_pc (next0), .wrong (wrong0));
    ex_slot u_alu1 (.x (e1), .rs1_data (x_a[1]), .rs2_data (x_b[1]), .y (y1), .cf (cf1), .taken (taken1), .next_pc (next1), .wrong (wrong1));

    // 两个 ALU 都发现猜错，听更老的那条；已经改过道的，只有更老的分支才能再改一次
    logic       bad0, bad1;
    logic [5:0] age0, age1, age_e;
    assign age0     = (x_id[0] - head) & 6'(ROB - 1);
    assign age1     = (x_id[1] - head) & 6'(ROB - 1);
    assign age_e    = (early_id - head) & 6'(ROB - 1);
    assign bad0     = x_go[0] && wrong0 && !y0.sys.exc && (!ahead || age0 < age_e);
    assign bad1     = x_go[1] && wrong1 && !y1.sys.exc && (!ahead || age1 < age_e)
                   && !(bad0 && age0 < age1);
    assign early    = (bad0 || bad1) && !flush;
    assign new_id   = bad1 ? x_id[1] : x_id[0];
    assign early_pc = bad1 ? next1 : next0;
    // 清空要是因为那条已经改过道的分支，取指早就在对的路上了，不用再动
    assign front    = early || (flush && !(ahead && go0 && rob_wrong[h0] && early_id == head));
    always_ff @(posedge clk) begin
        if (rst || flush) ahead <= 1'b0;
        else if (early)   ahead <= 1'b1;
        if (early)        early_id <= new_id;
    end

    // ───────────────────────── EX：乘除 ─────────────────────────
    // verilator lint_off UNUSEDSIGNAL
    id_ex_t          md_x;
    // verilator lint_on UNUSEDSIGNAL
    logic            md_go, md_busy, md_fire, md_v;
    logic [0:0]      md_gov;
    logic [XW-1:0]   md_xv;
    logic [5:0]      md_id, md_id_q;
    logic [31:0]     md_a, md_b, md_val;
    rs #(.N (MDRS), .PICKS (1), .BUSES (BUSES), .ROB (ROB), .INORDER (1'b1), .W (XW)) u_rs_md (
        .clk, .rst (rst || flush), .head,
        .put ({disp1 && p1.muldiv, disp0 && p0.muldiv}), .in_x ({d1, d0}), .in_id ({tail1, tail}),
        .in_rdy (op_rdy), .in_tag (op_tag), .in_val (op_val), .free (md_free), .cdb_v, .cdb_id, .cdb_val,
        .accept (!md_busy), .go (md_gov), .out_x (md_xv), .out_id (md_id), .out_a (md_a), .out_b (md_b)
    );
    assign md_x    = md_xv;
    assign md_go   = md_gov[0];
    assign md_fire = md_go && !md_busy && !flush;
    muldiv u_md (
        .clk, .rst (rst || flush), .valid (md_go), .go (1'b1), .funct3 (md_x.insn[14:12]), .a (md_a), .b (md_b), .busy (md_busy), .result (md_val)
    );
    always_ff @(posedge clk) begin                                  // 结果在下一个周期出来
        md_v    <= md_fire && !rst;
        md_id_q <= md_id;
    end

    // ───────────────────────── EX：访存 ─────────────────────────
    logic            ld_v, sd_v, sd_exc, st_go, st_second;
    // verilator lint_off UNUSEDSIGNAL
    logic [5:0]      ld_id, sd_id;
    // verilator lint_on UNUSEDSIGNAL
    logic [31:0]     ld_val, sd_tval;
    logic [3:0]      sd_cause;
    logic [1:0]      mem_pop;
    rv_pkg::retire_t mr0, mr1;
    lsq #(.N (LSQ), .BUSES (BUSES), .RAM_BASE (RESET_PC), .RAM_BYTES (RAM_BYTES)) u_lsq (
        .clk, .rst, .flush,
        .put ({disp1 && p1.mem, disp0 && p0.mem}), .in_x0 (d0), .in_x1 (d1), .in_id ({tail1, tail}),
        .in_rdy (op_rdy), .in_tag (op_tag), .in_val (op_val), .free (lsq_free), .cdb_v, .cdb_id, .cdb_val,
        .rob_some (used != 7'd0), .rob_head (head), .pop (mem_pop), .st_go, .st_second,
        .ld_v, .ld_id, .ld_val, .st_v (sd_v), .st_id (sd_id), .st_exc (sd_exc), .st_cause (sd_cause), .st_tval (sd_tval),
        .dreq_valid, .dreq_we, .dreq_addr, .dreq_wdata, .dreq_wstrb, .dreq_id, .dreq_ready, .dresp_valid, .dresp_id, .dresp_data,
        .ret0 (mr0), .ret1 (mr1)
    );

    assign cdb_v   = {md_v,    ld_v,   x_go[1],   x_go[0]};
    assign cdb_id  = {md_id_q, ld_id,  x_id[1],   x_id[0]};
    assign cdb_val = {md_val,  ld_val, y1.result, y0.result};

    // ───────────────────────── ROB 的内容：派遣时填一半，完成时填另一半 ─────────────────────────
    sys_t bad_addr;
    always_comb begin
        bad_addr       = '0;
        bad_addr.exc   = 1'b1;
        bad_addr.cause = sd_cause;
        bad_addr.tval  = sd_tval;
    end
    always_ff @(posedge clk) begin
        if (disp0) begin
            rob_done[t0]  <= 1'b0;
            rob_we[t0]    <= p0.we;
            rob_rd[t0]    <= p0.rd;
            rob_pc[t0]    <= d0.pc;
            rob_npc[t0]   <= d0.pc + 32'd4;
            rob_wrong[t0] <= d0.pred_next != d0.pc + 32'd4;         // 分支由 ALU 改写；别的指令，下一条就是 pc + 4
            rob_cf[t0]    <= 1'b0;
            rob_taken[t0] <= 1'b0;
            rob_mem[t0]   <= p0.mem;
            rob_st[t0]    <= d0.ctrl.mem_we;
            rob_halt[t0]  <= d0.ctrl.halt;
            rob_sys[t0]   <= d0.sys;
        end
        if (disp1) begin
            rob_done[t1]  <= 1'b0;
            rob_we[t1]    <= p1.we;
            rob_rd[t1]    <= p1.rd;
            rob_pc[t1]    <= d1.pc;
            rob_npc[t1]   <= d1.pc + 32'd4;
            rob_wrong[t1] <= d1.pred_next != d1.pc + 32'd4;
            rob_cf[t1]    <= 1'b0;
            rob_taken[t1] <= 1'b0;
            rob_mem[t1]   <= p1.mem;
            rob_st[t1]    <= d1.ctrl.mem_we;
            rob_halt[t1]  <= d1.ctrl.halt;
            rob_sys[t1]   <= d1.sys;
        end
        for (int b = 0; b < BUSES; b++)                             // 总线上的结果
            if (cdb_v[b]) begin
                rob_done[IDW'(cdb_id[b])] <= 1'b1;
                rob_val[IDW'(cdb_id[b])]  <= cdb_val[b];
            end
        if (x_go[0]) begin                                          // ALU 还知道真正的方向
            rob_npc[x_id[0][IDW-1:0]]   <= next0;
            rob_wrong[x_id[0][IDW-1:0]] <= wrong0;
            rob_cf[x_id[0][IDW-1:0]]    <= cf0;
            rob_taken[x_id[0][IDW-1:0]] <= cf0 && taken0;
            rob_sys[x_id[0][IDW-1:0]]   <= y0.sys;
        end
        if (x_go[1]) begin
            rob_npc[x_id[1][IDW-1:0]]   <= next1;
            rob_wrong[x_id[1][IDW-1:0]] <= wrong1;
            rob_cf[x_id[1][IDW-1:0]]    <= cf1;
            rob_taken[x_id[1][IDW-1:0]] <= cf1 && taken1;
            rob_sys[x_id[1][IDW-1:0]]   <= y1.sys;
        end
        if (sd_v) begin                                             // 存数准备好了，或者地址有问题
            rob_done[sd_id[IDW-1:0]] <= 1'b1;
            if (sd_exc) rob_sys[sd_id[IDW-1:0]] <= bad_addr;
        end
    end

    // ───────────────────────── CM：提交 ─────────────────────────
    // CSR、mret、停机的 ebreak 都是单独在 ROB 里的，所以它们只会是第一条，也没有第二条
    logic        ok0, ok1, exc0, trap, take_irq, fresh, csr_bad, irq_pending;
    logic [31:0] csr_rdata, trap_target, mepc, irq_cause, arch_pc;
    assign s0   = rob_sys[h0];
    assign s1   = rob_sys[h1];
    assign ok0  = used != 7'd0 && rob_done[h0] && !stopped;
    assign exc0 = s0.exc || (s0.csr && csr_bad);

    // 中断插在“已经提交的”和“还没提交的”之间，没提交的全部作废，回来再取一遍。只有两个时候可以插进来：
    // ROB 是空的；或者一条指令刚刚变成最老的（fresh：上个周期有人提交）。错过这一刻，就等它提交：
    // 除法已经算了一半，读设备的请求已经发出去，都不能再丢掉重来
    assign take_irq = irq_pending && (used == 7'd0 || fresh) && !stopped;
    assign trap     = take_irq || (ok0 && exc0);

    // 存数到这时才写存储器，口忙就等。第二条也要提交的话：第一条不能改了方向，两条里最多一条存数、一条分支
    logic st0, st1;
    assign st0 = ok0 && !exc0 && !take_irq && rob_st[h0];
    assign go0 = ok0 && !exc0 && !take_irq && (!rob_st[h0] || dreq_ready);
    assign ok1 = WIDTH == 2 && used > 7'd1 && rob_done[h1] && !s1.exc && !rob_wrong[h1] && !rob_wrong[h0]
              && !(rob_st[h0] && rob_st[h1]) && !(rob_cf[h0] && rob_cf[h1]);
    assign st1 = go0 && ok1 && rob_st[h1];
    assign go1 = go0 && ok1 && (!rob_st[h1] || dreq_ready);
    assign st_go     = st0 || st1;
    assign st_second = st1 && rob_mem[h0];
    assign mem_pop   = {1'b0, go0 && rob_mem[h0]} + {1'b0, go1 && rob_mem[h1]};

    assign cm_we    = {go1 && rob_we[h1], go0 && rob_we[h0]};
    assign cm_val0  = s0.csr ? csr_rdata : rob_val[h0];             // CSR 指令：ROB 里记的是源操作数，旧值现在才读
    assign flush    = trap || (go0 && (rob_wrong[h0] || s0.mret));
    assign flush_pc = trap ? trap_target : s0.mret ? mepc : rob_npc[h0];

    always_ff @(posedge clk) begin
        if (rst) begin
            head     <= '0;
            used     <= '0;
            draining <= 1'b0;
            stopped  <= 1'b0;
            fresh    <= 1'b0;
            arch_pc  <= RESET_PC;
        end else begin
            head <= (head + {5'd0, go0} + {5'd0, go1}) & 6'(ROB - 1);
            used <= flush ? 7'd0 : used + {5'd0, pop} - {6'd0, go0} - {6'd0, go1};
            if (flush || go0)             draining <= 1'b0;
            if (disp0 && p0.alone)        draining <= 1'b1;
            if (go0 && rob_halt[h0])      stopped  <= 1'b1;
            fresh <= go0;
            if (flush)                    arch_pc  <= flush_pc;     // 程序真正走到了哪里：下一条要提交的指令的地址
            else if (go1)                 arch_pc  <= rob_npc[h1];
            else if (go0)                 arch_pc  <= rob_npc[h0];
        end
    end

    // 提交时才告诉分支预测，错路上的分支就不会把它教坏
    assign up_valid  = (go0 && (rob_cf[h0] || rob_wrong[h0])) || (go1 && rob_cf[h1]);
    assign up_pc     = (go1 && rob_cf[h1]) ? rob_pc[h1]    : rob_pc[h0];
    assign up_taken  = (go1 && rob_cf[h1]) ? rob_taken[h1] : rob_taken[h0];
    assign up_target = (go1 && rob_cf[h1]) ? rob_npc[h1]   : rob_npc[h0];

    csr u_csr (
        .clk, .rst,
        .addr (s0.tval[31:20]), .op (s0.csr_op), .wen (s0.csr_wen), .src (rob_val[h0]),      // 译码时把整条指令放进了 tval
        .commit (go0 && s0.csr), .rdata (csr_rdata), .bad (csr_bad),
        .trap, .trap_pc (take_irq ? arch_pc : rob_pc[h0]),
        .trap_cause (take_irq ? irq_cause : s0.exc ? {28'b0, s0.cause} : 32'd2), .trap_tval (take_irq ? 32'd0 : s0.tval),
        .mret (go0 && s0.mret), .trap_target, .mepc,
        .irq_software, .irq_timer, .irq_external, .irq_pending, .irq_cause,
        .mtime, .retired ({1'b0, go0} + {1'b0, go1})
    );

    // ───────────────────────── 退休记录（只为验证）─────────────────────────
    logic [ROB-1:0][$bits(ret0)-1:0] rob_ret;
    rv_pkg::retire_t                 md_ret, c0, c1;
    logic                            intr_mark;                     // 下一条提交的，是中断 handler 的第一条
    logic [31:0]                     intr_cause;
    always_comb begin
        md_ret          = '0;
        md_ret.pc       = md_x.pc;
        md_ret.insn     = md_x.insn;
        md_ret.next_pc  = md_x.pc + 32'd4;
        md_ret.rs1      = md_x.insn[19:15];
        md_ret.rs1_data = md_a;
        md_ret.rs2      = md_x.insn[24:20];
        md_ret.rs2_data = md_b;
    end
    always_ff @(posedge clk) begin
        if (x_go[0]) rob_ret[x_id[0][IDW-1:0]] <= y0.ret;
        if (x_go[1]) rob_ret[x_id[1][IDW-1:0]] <= y1.ret;
        if (md_fire) rob_ret[md_id[IDW-1:0]]   <= md_ret;
        if (rst) begin
            intr_mark  <= 1'b0;
            intr_cause <= 32'd0;
        end else if (take_irq) begin
            intr_mark  <= 1'b1;
            intr_cause <= irq_cause;
        end else if (go0 || trap) begin
            intr_mark  <= 1'b0;
        end
    end
    always_comb begin
        c0         = rob_mem[h0] ? mr0 : rob_ret[h0];
        c1         = rob_mem[h1] ? (rob_mem[h0] ? mr1 : mr0) : rob_ret[h1];
        ret0       = c0;
        ret0.valid = go0 || (trap && !take_irq);
        ret0.intr  = intr_mark;
        ret0.cause = intr_mark ? intr_cause : 32'd0;
        if (exc0) begin
            ret0.trap    = 1'b1;
            ret0.cause   = s0.exc ? {28'b0, s0.cause} : 32'd2;
            ret0.next_pc = trap_target;
        end else begin
            if (s0.mret) ret0.next_pc = mepc;
            if (rob_we[h0]) begin
                ret0.rd      = rob_rd[h0];
                ret0.rd_data = cm_val0;
            end
        end
        ret1       = c1;
        ret1.valid = go1;
        if (rob_we[h1]) begin
            ret1.rd      = rob_rd[h1];
            ret1.rd_data = rob_val[h1];
        end
    end
    assign halt    = go0 && rob_halt[h0];
    assign illegal = 1'b0;                                          // 非法指令走异常，不停机

    // ───────────────────────── 性能计数 ─────────────────────────
    // 每个周期有两次派遣的机会。编号 11 – 14 是双发射没有的几种原因，名字在 tb/sim_main.cpp 里
    localparam logic [3:0] FULL_ROB = 4'd11, FULL_RS = 4'd12, FULL_LSQ = 4'd13, DRAIN = 4'd14;
    logic       refill;
    logic [3:0] why0, why1;
    logic [6:0] owe, lost;                                          // 作废了、还没有报的条数；一个周期最多报 7 条
    always_ff @(posedge clk) begin
        if (rst || flush || early) refill <= 1'b1;
        else if (p0.valid) refill <= 1'b0;
    end
    assign lost = flush ? used - {6'd0, go0} - {6'd0, trap && !take_irq} : 7'd0;
    always_ff @(posedge clk) begin
        if (rst) owe <= 7'd0;
        else     owe <= owe + lost - {4'd0, perf.squashed};
    end
    always_comb begin
        if (flush || early || ahead || (!p0.valid && refill)) why0 = W_REFILL;
        else if (!p0.valid)                              why0 = W_FETCH;
        else if (draining || (p0.alone && used != 7'd0)) why0 = DRAIN;
        else if (int'(used) >= ROB)                      why0 = FULL_ROB;
        else if (!room0)                                 why0 = p0.mem ? FULL_LSQ : FULL_RS;
        else                                             why0 = W_OK;
        why1 = why0;
        if (why0 == W_OK) begin
            if (WIDTH == 1)                              why1 = W_SINGLE;
            else if (!p1.valid)                          why1 = W_FETCH;
            else if (p0.alone || p1.alone)               why1 = W_ALONE;
            else if (int'(used) >= ROB - 1)              why1 = FULL_ROB;
            else if (!room1)                             why1 = p1.mem ? FULL_LSQ : FULL_RS;
        end
    end
    assign perf = {!stopped, why0, why1, (owe > 7'd7) ? 3'd7 : owe[2:0], up_valid && (rob_cf[h0] || (go1 && rob_cf[h1])), go0 && rob_wrong[h0]};
endmodule
