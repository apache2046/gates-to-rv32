// 双发射的 RV32IM 处理器：还是 IF ID EX MEM WB 五级，每一段并排放两条指令。
// 每一段有两个槽，0 号槽装老的一条，1 号槽装新的一条；1 号槽里有指令，0 号槽里一定也有。
//
// 一个槽自己的事（译码、运算、选写回的值）写在 id_slot、ex_slot、mem_slot 里，各例化两份。
// 这个文件只管两条之间的事：能不能一起走，谁的结果给谁，前一条出了事后一条怎么办，只有一份的部件给谁用。
module core_dual #(
    parameter logic [31:0] RESET_PC     = 32'h0000_0000,
    parameter logic [31:0] RAM_BYTES    = 32'h0001_0000,           // 内存从 RESET_PC 开始，有这么大
    parameter bit          EBREAK_HALTS = (RESET_PC == 32'd0),     // 小地图用 ebreak 停机
    parameter bit          DUAL         = 1'b1,                    // 0：1 号槽永远空着，就是一颗单发射的核
    parameter int          IQ_DEPTH     = 4,                       // 取指队列几格。2：取进来的一对走完了才取下一对
    parameter int          BTB_ENTRIES  = 64                       // 0：总猜分支不跳
) (
    input  logic        clk,
    input  logic        rst,
    // 取指口：一次给出 8 字节对齐的两条指令
    output logic [31:0] imem_addr,
    input  logic [63:0] imem_rdata,
    // 访存口：只有一个。ready 为 0 时请求保持不变，整条流水线等着
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    input  logic        dmem_ready,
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
    id_ex_t  id_ex0,  id_ex1;
    ex_mem_t ex_mem0, ex_mem1;
    mem_wb_t mem_wb0, mem_wb1;

    // 流水线怎样走，全由这几个信号决定，定义在后面
    logic        ex_hold;                     // EX 段走不了：IF、ID、EX 都停在原地
    logic        mem_hold;                    // MEM 段在等存储器：MEM 也停在原地
    logic        redirect;                    // EX 段发现取指猜错了
    logic [31:0] redirect_pc;
    logic        ex_stop;                     // EX 段是停机的 ebreak
    logic        flush_all;                   // MEM 段进 trap 或者执行 mret：它后面的全部作废
    logic [31:0] flush_pc;
    logic        kill;                        // 作废取指队列和 ID 段里的指令
    assign kill = redirect || ex_stop || flush_all;

    // ───────────────────────── IF：一次取两条 ─────────────────────────
    logic [31:0]                   pc, block, guess0, guess1;
    logic                          stopped, room, fetch, v0, v1, fault, unused;
    logic [1:0]                    take, push, pop;
    fetch_t                        f0, f1, q0, q1;                  // f：刚取到的一对；q：队头的一对
    logic [$clog2(IQ_DEPTH+1)-1:0] count;                           // 队列里有几条

    assign block     = {pc[31:3], 3'b000};
    assign imem_addr = block;
    assign fetch     = room && !stopped;
    assign fault     = !((block - RESET_PC) < RAM_BYTES);           // 只能从内存里取指令
    assign unused    = &{1'b0, pc[1:0]};                            // 指令都在 4 的倍数上；要跳到别处的，先引发异常

    logic        up_valid, up_taken;
    logic [31:0] up_pc, up_target;
    btb #(.ENTRIES (BTB_ENTRIES / 2)) u_btb0 (                      // 块里的两个位置各有一张表
        .clk, .rst, .block, .take (take[0]), .target (guess0), .up_valid (up_valid && !up_pc[2]), .up_block (up_pc), .up_taken, .up_target
    );
    btb #(.ENTRIES (BTB_ENTRIES / 2)) u_btb1 (
        .clk, .rst, .block, .take (take[1]), .target (guess1), .up_valid (up_valid && up_pc[2]),  .up_block (up_pc), .up_taken, .up_target
    );

    // 跳进来的地址可能落在 8 字节块的后半，那么前半的那条不要；前半的那条猜了要跳，后半的那条不要
    assign v0 = !pc[2];
    assign v1 = !(v0 && take[0]);
    assign f0 = {block,         imem_rdata[31:0],  take[0] ? guess0 : block + 32'd4, fault};   // 次序同 fetch_t
    assign f1 = {block + 32'd4, imem_rdata[63:32], take[1] ? guess1 : block + 32'd8, fault};

    always_ff @(posedge clk) begin
        if (rst)            pc <= RESET_PC;
        else if (flush_all) pc <= flush_pc;                         // 越靠后的段越老，老的说了算
        else if (redirect)  pc <= redirect_pc;
        else if (fetch)     pc <= v1 ? f1.pred_next : f0.pred_next;
    end

    assign push = !fetch ? 2'd0 : (v0 && v1) ? 2'd2 : 2'd1;
    iqueue #(.W ($bits(f0)), .DEPTH (IQ_DEPTH)) u_iq (
        .clk, .rst (rst || kill), .push, .in0 (v0 ? f0 : f1), .in1 (f1), .pop, .count, .out0 (q0), .out1 (q1), .room
    );

    // ───────────────────────── ID：译码、读寄存器、决定走几条 ─────────────────────────
    id_ex_t d0, d1;
    pick_t  p0, p1;
    id_slot #(.EBREAK_HALTS (EBREAK_HALTS)) u_id0 (.valid (count != 0), .f (q0), .d (d0), .p (p0));
    id_slot #(.EBREAK_HALTS (EBREAK_HALTS)) u_id1 (.valid (count > 1),  .f (q1), .d (d1), .p (p1));

    logic [3:0][4:0]  id_rs;                                        // 四个操作数：{1 号槽 rs2, rs1, 0 号槽 rs2, rs1}
    logic [3:0][31:0] id_data;
    assign id_rs = {p1.rs2, p1.rs1, p0.rs2, p0.rs1};

    regfile2 #(.READS (4), .WRITES (2)) u_regs (
        .clk,
        .we    ({mem_wb1.valid && mem_wb1.we, mem_wb0.valid && mem_wb0.we}),
        .waddr ({mem_wb1.rd, mem_wb0.rd}),
        .wdata ({mem_wb1.wb_data, mem_wb0.wb_data}),
        .raddr (id_rs), .rdata (id_data)
    );

    // 操作数的最新生产者就在 EX 段，而且它的结果要到 MEM 段末尾才有（取数、乘除、CSR）：来不及，得等一个周期
    logic       ex_we0, ex_we1, ex_late0, ex_late1, late0, late1;
    logic [4:0] ex_rd0, ex_rd1;
    logic [3:0] id_late;
    assign ex_rd0   = id_ex0.insn[11:7];
    assign ex_rd1   = id_ex1.insn[11:7];
    assign ex_we0   = id_ex0.valid && id_ex0.ctrl.reg_we && ex_rd0 != 5'd0;
    assign ex_we1   = id_ex1.valid && id_ex1.ctrl.reg_we && ex_rd1 != 5'd0;
    assign ex_late0 = id_ex0.ctrl.mem_re || id_ex0.muldiv || id_ex0.sys.csr;
    assign ex_late1 = id_ex1.ctrl.mem_re || id_ex1.muldiv || id_ex1.sys.csr;
    always_comb begin
        for (int k = 0; k < 4; k++)
            id_late[k] = (ex_we1 && ex_rd1 == id_rs[k]) ? ex_late1 : (ex_we0 && ex_rd0 == id_rs[k]) && ex_late0;
    end
    assign late0 = (p0.uses_rs1 && id_late[0]) || (p0.uses_rs2 && id_late[1]);
    assign late1 = (p1.uses_rs1 && id_late[2]) || (p1.uses_rs2 && id_late[3]);

    // ── 能走几条：配对规则在 pair_rule.sv ──
    logic issue0, issue1;
    why_t rule, why;
    pair_rule u_rule (.a (p0), .b (p1), .b_late (late1), .why (rule));
    // 第二条是存数，只有要存的那个值来自第一条，而且第一条在 EX 段末尾就有结果：也能一起走
    logic store_ok;
    assign store_ok = d1.ctrl.mem_we && p0.we && p0.rd == p1.rs2 && p0.rd != p1.rs1
                      && !p0.mem && !p0.muldiv;
    always_comb begin
        why = rule;
        if (rule == W_RAW && store_ok) begin
            if (id_late[2]) why = W_LATE;             // 地址还在等取数的结果，就还得等
            else            why = W_OK;
        end
        if (!DUAL) why = W_SINGLE;
    end
    assign issue0 = p0.valid && !late0 && !ex_hold;
    assign issue1 = issue0 && why == W_OK;                // 老的不走，新的也不能走：这就是“按序”
    assign pop    = {1'b0, issue0} + {1'b0, issue1};

    // ───────────────────────── ID/EX ─────────────────────────
    logic [3:0][31:0] ex_data;                                      // 经过 forwarding 的四个操作数
    always_ff @(posedge clk) begin
        if (rst || kill) begin
            id_ex0 <= '0;
            id_ex1 <= '0;
        end else if (ex_hold) begin                                 // 停着的时候，每个周期都把刚拿到的操作数存下来：
            id_ex0.rs1_data <= ex_data[0];                          // 给出它的那条指令过两个周期就离开流水线了
            id_ex0.rs2_data <= ex_data[1];
            id_ex1.rs1_data <= ex_data[2];
            id_ex1.rs2_data <= ex_data[3];
        end else begin
            id_ex0          <= d0;
            id_ex0.valid    <= issue0;
            id_ex0.rs1_data <= id_data[0];
            id_ex0.rs2_data <= id_data[1];
            id_ex1          <= d1;
            id_ex1.valid    <= issue1;
            id_ex1.rs1_data <= id_data[2];
            id_ex1.rs2_data <= id_data[3];
        end
    end

    // ───────────────────────── EX：两个 ALU ─────────────────────────
    ex_mem_t     x0, x1;
    logic        cf0, cf1, taken0, taken1, wrong0, wrong1;
    logic [31:0] next0, next1;

    // 四个来源，从新到旧：MEM 段的 1 号、0 号，WB 段的 1 号、0 号
    fwdnet #(.OPS (4), .SRCS (4)) u_fwd (
        .rs       ({id_ex1.insn[24:20], id_ex1.insn[19:15], id_ex0.insn[24:20], id_ex0.insn[19:15]}),
        .rf_data  ({id_ex1.rs2_data, id_ex1.rs1_data, id_ex0.rs2_data, id_ex0.rs1_data}),
        .src_we   ({mem_wb0.valid && mem_wb0.we, mem_wb1.valid && mem_wb1.we,
                    ex_mem0.valid && ex_mem0.ctrl.reg_we && ex_mem0.rd != 5'd0, ex_mem1.valid && ex_mem1.ctrl.reg_we && ex_mem1.rd != 5'd0}),
        .src_rd   ({mem_wb0.rd,      mem_wb1.rd,      ex_mem0.rd,     ex_mem1.rd}),
        .src_data ({mem_wb0.wb_data, mem_wb1.wb_data, ex_mem0.result, ex_mem1.result}),
        .data     (ex_data)
    );

    ex_slot u_ex0 (.x (id_ex0), .rs1_data (ex_data[0]), .rs2_data (ex_data[1]), .y (x0), .cf (cf0), .taken (taken0), .next_pc (next0), .wrong (wrong0));
    ex_slot u_ex1 (.x (id_ex1), .rs1_data (ex_data[2]), .rs2_data (ex_data[3]), .y (x1), .cf (cf1), .taken (taken1), .next_pc (next1), .wrong (wrong1));

    // 乘除部件：配对规则保证两个槽里最多一条要用它。0 号槽猜错了方向，1 号槽里的就是错的路上的，不能开始算
    logic        md_sel, md_valid, md_busy;
    logic [31:0] md_result;
    assign md_sel   = id_ex1.valid && id_ex1.muldiv;                                       // 1：给 1 号槽用
    assign md_valid = (id_ex0.valid && id_ex0.muldiv) || (md_sel && !wrong0);
    muldiv u_md (
        .clk, .rst (rst || flush_all), .valid (md_valid), .go (!mem_hold),
        .funct3 (md_sel ? id_ex1.insn[14:12] : id_ex0.insn[14:12]),
        .a      (md_sel ? ex_data[2] : ex_data[0]),
        .b      (md_sel ? ex_data[3] : ex_data[1]),
        .busy (md_busy), .result (md_result)
    );

    // 核对方向。只在这一对真的往前走的那个周期动手，免得等待的时候反复冲刷
    logic ex_go;
    assign ex_hold     = mem_hold || md_busy;
    assign ex_go       = !ex_hold && !flush_all;
    assign redirect    = ex_go && (wrong0 || wrong1);
    assign redirect_pc = (wrong1 && !wrong0) ? next1 : next0;                              // 老的说了算
    assign ex_stop     = ex_go && id_ex0.valid && id_ex0.ctrl.halt;                        // ebreak 单独走，一定在 0 号槽

    // 把结果告诉分支预测。一对里最多一条分支，看是哪个槽的
    logic up_sel;
    assign up_sel      = (wrong1 || cf1) && !wrong0 && !cf0;
    assign up_valid    = ex_go && (wrong0 || cf0 || wrong1 || cf1);
    assign up_pc       = up_sel ? id_ex1.pc     : id_ex0.pc;
    assign up_taken    = up_sel ? cf1 && taken1 : cf0 && taken0;
    assign up_target   = up_sel ? next1         : next0;

    always_ff @(posedge clk) begin
        if (rst)          stopped <= 1'b0;
        else if (ex_stop) stopped <= 1'b1;
    end

    // ───────────────────────── EX/MEM ─────────────────────────
    always_ff @(posedge clk) begin
        if (rst || flush_all) begin
            ex_mem0 <= '0;
            ex_mem1 <= '0;
        end else if (!mem_hold) begin
            ex_mem0       <= x0;
            ex_mem1       <= x1;
            if (id_ex1.ctrl.mem_we && ex_we0 && ex_rd0 == id_ex1.insn[24:20]) begin
                ex_mem1.store_data   <= x0.result;    // 选在 ALU 的后面：不经过 1 号槽的 ALU
                ex_mem1.ret.rs2_data <= x0.result;
            end
            ex_mem0.valid <= id_ex0.valid && !md_busy;                                     // 除法没算完：往 MEM 送气泡
            ex_mem1.valid <= id_ex1.valid && !md_busy && !wrong0;                          // 0 号槽改了方向，1 号槽的不该执行
        end
    end

    // ───────────────────────── MEM：一个访存口，一份 CSR，在这里决定 trap ─────────────────────────
    mem_wb_t     m0, m1;
    logic        exc0, exc1, req0, req1, trap0, trap1, take_irq, do_mret;
    logic [31:0] cause0, cause1, tval0, tval1;
    logic [31:0] csr_rdata, trap_target, trap_cause, mepc, irq_cause, load_data;
    logic        csr_bad, irq_pending;
    logic        started;                                                                  // 这次访存上个周期就开始了
    logic [1:0]  retired;
    logic        intr_mark;                                                                // 下一条走过 MEM 段的，是中断 handler 的第一条
    logic [31:0] intr_cause;

    mem_slot #(.RAM_BASE (RESET_PC), .RAM_BYTES (RAM_BYTES)) u_mem0 (
        .x (ex_mem0), .csr_bad, .csr_rdata, .md_result, .load_data, .exc (exc0), .cause (cause0), .tval (tval0), .mem_req (req0), .y (m0),
        .dmem_rdata, .trap_target, .intr (intr_mark), .intr_cause
    );
    mem_slot #(.RAM_BASE (RESET_PC), .RAM_BYTES (RAM_BYTES)) u_mem1 (
        .x (ex_mem1), .csr_bad, .csr_rdata, .md_result, .load_data, .exc (exc1), .cause (cause1), .tval (tval1), .mem_req (req1), .y (m1),
        .dmem_rdata, .trap_target, .intr (1'b0), .intr_cause (32'd0)
    );

    // 中断顶掉 0 号槽里的指令，回来再重做。两种情形要让它先做完：访存已经开始了；除法花了三十多个周期刚算完，
    // 这时丢掉它，中断来得密一些，它就永远算不完
    logic no_irq;
    assign no_irq    = started || ex_mem0.ctrl.halt || ex_mem0.muldiv || (ex_mem1.valid && ex_mem1.muldiv);
    assign take_irq  = ex_mem0.valid && irq_pending && !no_irq;

    // 按程序的次序想：0 号槽出了事，1 号槽就当没来过；0 号槽没事，它照常执行完，再轮到 1 号槽的异常
    assign trap0     = take_irq || exc0;
    assign trap1     = exc1 && !trap0 && !mem_hold;
    assign do_mret   = ex_mem0.valid && ex_mem0.sys.mret && !trap0;
    assign flush_all = trap0 || trap1 || do_mret;
    assign flush_pc  = do_mret ? mepc : trap_target;

    // 访存口：最多一条在用。1 号槽的访存要等到确定 0 号槽没有出事
    logic        use0, use1;
    logic [31:0] mem_addr, mem_wdata;
    logic [2:0]  mem_funct3;
    assign use0       = req0 && !take_irq;
    assign use1       = req1 && !trap0;
    assign mem_addr   = use1 ? ex_mem1.result     : ex_mem0.result;
    assign mem_wdata  = use1 ? ex_mem1.store_data : ex_mem0.store_data;
    assign mem_funct3 = use1 ? ex_mem1.funct3     : ex_mem0.funct3;

    lsu u_lsu (
        .offset (mem_addr[1:0]), .funct3 (mem_funct3),
        .we ((use0 && ex_mem0.ctrl.mem_we) || (use1 && ex_mem1.ctrl.mem_we)),
        .store_data (mem_wdata), .wstrb (dmem_wstrb), .wdata (dmem_wdata), .rdata (dmem_rdata), .load_data
    );
    assign dmem_addr = {mem_addr[31:2], 2'b00};
    assign dmem_re   = (use0 && ex_mem0.ctrl.mem_re) || (use1 && ex_mem1.ctrl.mem_re);
    assign mem_hold  = (use0 || use1) && !dmem_ready;

    always_ff @(posedge clk) begin
        if (rst) started <= 1'b0;
        else     started <= mem_hold;
    end

    // CSR 指令、mret 都单独走，所以只看 0 号槽
    logic trap_sel;
    assign trap_sel   = exc1 && !trap0;                                                    // 1：引发异常的是 1 号槽
    assign trap_cause = take_irq ? irq_cause : trap_sel ? cause1 : cause0;
    assign retired    = mem_hold ? 2'd0 : {1'b0, ex_mem0.valid && !trap0} + {1'b0, ex_mem1.valid && !trap0 && !exc1};
    csr u_csr (
        .clk, .rst,
        .addr (ex_mem0.csr_addr), .op (ex_mem0.sys.csr_op), .wen (ex_mem0.sys.csr_wen), .src (ex_mem0.result),
        .commit (ex_mem0.valid && ex_mem0.sys.csr && !trap0), .rdata (csr_rdata), .bad (csr_bad),
        .trap (trap0 || trap1), .trap_pc (trap_sel ? ex_mem1.pc : ex_mem0.pc), .trap_cause,
        .trap_tval (take_irq ? 32'd0 : trap_sel ? tval1 : tval0),
        .mret (do_mret), .trap_target, .mepc,
        .irq_software, .irq_timer, .irq_external, .irq_pending, .irq_cause,
        .mtime, .retired
    );

    always_ff @(posedge clk) begin
        if (rst) begin
            intr_mark  <= 1'b0;
            intr_cause <= 32'd0;
        end else if (take_irq) begin
            intr_mark  <= 1'b1;
            intr_cause <= irq_cause;
        end else if (ex_mem0.valid && !mem_hold) begin
            intr_mark  <= 1'b0;
        end
    end

    // ───────────────────────── MEM/WB 与 WB ─────────────────────────
    always_ff @(posedge clk) begin
        if (rst) begin
            mem_wb0 <= '0;
            mem_wb1 <= '0;
        end else begin
            mem_wb0       <= m0;
            mem_wb1       <= m1;
            mem_wb0.valid <= ex_mem0.valid && !mem_hold && !take_irq;                      // 被中断顶掉的指令不算执行过
            mem_wb1.valid <= ex_mem1.valid && !mem_hold && !trap0;
            if (do_mret) mem_wb0.ret.next_pc <= mepc;
        end
    end

    assign halt    = (mem_wb0.valid && mem_wb0.halt) || (mem_wb1.valid && mem_wb1.halt);
    assign illegal = 1'b0;                                                                 // 非法指令走异常，不停机
    always_comb begin
        ret0       = mem_wb0.ret;
        ret1       = mem_wb1.ret;
        ret0.valid = mem_wb0.valid;
        ret1.valid = mem_wb1.valid;
    end

    // ───────────────────────── 性能计数 ─────────────────────────
    // 每个周期两个槽。0 号槽空着，1 号槽也跟着空，算同一个原因；0 号槽走了，1 号槽的原因由配对规则给出
    logic refill;                                                                          // 改过方向之后，还没有等到第一条指令
    why_t why0, why1;
    always_ff @(posedge clk) begin
        if (rst || kill)   refill <= 1'b1;
        else if (p0.valid) refill <= 1'b0;
    end
    always_comb begin
        if (ex_hold)                  why0 = W_HOLD;
        else if (kill)                why0 = W_REFILL;
        else if (!p0.valid && refill) why0 = W_REFILL;
        else if (!p0.valid)           why0 = W_FETCH;
        else if (late0)               why0 = W_LATE;
        else                          why0 = W_OK;
        why1 = why0;
        if (why0 == W_OK)   why1 = why;
    end
    assign perf.count    = !stopped;
    assign perf.why0     = why0;
    assign perf.why1     = why1;
    assign perf.squashed = {2'b0, ex_mem0.valid && take_irq} + {2'b0, ex_mem1.valid && trap0}
                         + {2'b0, id_ex0.valid && flush_all} + {2'b0, id_ex1.valid && (flush_all || (ex_go && wrong0))};
    assign perf.cf       = ex_go && (cf0 || (cf1 && !wrong0));
    assign perf.wrong    = redirect;
endmodule
