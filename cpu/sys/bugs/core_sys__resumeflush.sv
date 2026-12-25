// core_sys：RV32IMAC_Zicsr_Zifencei_Zicntr，M 态和 U 态，顺序执行，每个周期最多一条指令。
//
//        ┌────────── fetch.sv ──────────┐
//   F1 ─► F2 ─► 队列 ─► D ─► X ─► M ─► W
//   选地址  cache    切指令   运算  提交点  写回
//          预测     译码     地址  访存、CSR、trap
//
// 流水线怎样“等”：每一级都有 valid（里面有一条指令）和 done（它在这一级的事做完了）；
//   go = valid && done && 下一级腾得出位置。各级自己等自己的，后面的级不会因为前面在等而停下，
//   等着的那一级后面如果是空位（气泡），气泡就被填掉。
//
// 只有 M 段能改向（猜错、trap、mret、fence.i、调试）。M 里总是最老的指令，不存在“谁优先”的问题；
//   它做决定的时候，比它年轻的指令都还没有改变过任何状态，直接作废就行。代价是猜错一次要 3 个周期。
module core_sys #(
    parameter logic [31:0] RESET_PC      = 32'h8000_0000,
    parameter bit          M_EXT         = 1'b1,
    parameter bit          A_EXT         = 1'b1,
    parameter bit          C_EXT         = 1'b1,
    parameter bit          U_MODE        = 1'b1,
    parameter int          BPRED         = 3,           // 0 不猜，1 静态，2 BTB，3 再加历史和返回栈
    parameter int          BTB_ENTRIES   = 256,
    parameter int          PHT_ENTRIES   = 1024,
    parameter int          IC_BYTES      = 4096,        // 0 = 没有 I-cache
    parameter int          IC_WAYS       = 2,
    parameter int          IC_LINE_BYTES = 16,
    parameter int          DC_BYTES      = 4096,        // 0 = 没有 D-cache
    parameter int          DC_WAYS       = 2,
    parameter int          DC_LINE_BYTES = 16,
    parameter bit          DC_WRITEBACK  = 1'b1,        // 1 写回 + 写分配，0 写穿 + 不分配
    parameter int          DC_WBUF       = 4,           // 写穿时几个 store 可以不等应答；0 = 都等
    parameter bit          FAST_MUL      = 1'b1,        // 1 流水线乘法器，0 逐位
    parameter bit          CUSTOM        = 1'b0,        // 1：opcode custom-0 交给 custom_unit.sv
    parameter bit          DEBUG         = 1'b1
) (
    input  logic               clk,
    input  logic               rst,
    // ── 取指总线（只读）──
    output logic               ibus_a_valid,
    input  logic               ibus_a_ready,
    output logic [31:0]        ibus_a_addr,
    output logic [7:0]         ibus_a_len,
    input  logic               ibus_r_valid,
    output logic               ibus_r_ready,
    input  logic [31:0]        ibus_r_data,
    input  logic               ibus_r_err,
    input  logic               ibus_r_last,
    // ── 数据总线 ──
    output logic               dbus_a_valid,
    input  logic               dbus_a_ready,
    output logic [31:0]        dbus_a_addr,
    output logic               dbus_a_write,
    output logic [7:0]         dbus_a_len,
    output logic               dbus_w_valid,
    input  logic               dbus_w_ready,
    output logic [31:0]        dbus_w_data,
    output logic [3:0]         dbus_w_strb,
    output logic               dbus_w_last,
    input  logic               dbus_r_valid,
    output logic               dbus_r_ready,
    input  logic [31:0]        dbus_r_data,
    input  logic               dbus_r_err,
    input  logic               dbus_r_last,
    // ── 中断与时间 ──
    input  logic               irq_software,
    input  logic               irq_timer,
    input  logic               irq_external,
    input  logic [63:0]        mtime,
    // ── 调试 ──
    input  logic               dbg_haltreq,
    input  logic               dbg_resumereq,
    output logic               dbg_halted,
    input  logic               dbg_cmd_valid,
    output logic               dbg_cmd_ready,
    input  sys_pkg::dbg_cmd_t  dbg_cmd,
    output logic               dbg_rsp_valid,
    output logic [31:0]        dbg_rsp_data,
    output logic               dbg_rsp_err,
    // ── 观察 ──
    output sys_pkg::perf_t     perf,
    output sys_pkg::retire_t   ret
);
    // ───────────────────────── 级间寄存器 ─────────────────────────
    typedef struct packed {                         // D → X
        logic              valid;
        sys_pkg::why_t     why;                     // 空着的话，是谁造成的（只为记账）
        logic              dbg;                     // 调试单元放进来的微操作
        logic [31:0]       pc;
        logic [31:0]       raw;                     // 机器码：CSR 编号、原子操作的种类、mtval 用它
        logic              is32;
        sys_pkg::ctrl_t    ctrl;
        logic              exc;                     // 已经带着异常
        logic [3:0]        cause;
        logic              replay;
        logic [4:0]        rs1;
        logic [4:0]        rs2;
        logic [4:0]        rd;
        logic [31:0]       rs1_data;
        logic [31:0]       rs2_data;
        logic [31:0]       imm;
        logic [31:0]       pred_next;               // 前端接着去了哪里
        sys_pkg::bp_meta_t meta;
    } x_reg_t;

    typedef struct packed {                         // X → M
        logic              valid;
        sys_pkg::why_t     why;
        logic              dbg;
        logic [31:0]       pc;
        logic [31:0]       raw;
        logic              is32;
        sys_pkg::ctrl_t    ctrl;
        logic              exc;
        logic [3:0]        cause;
        logic              replay;
        logic [4:0]        rs1;
        logic [4:0]        rs2;
        logic [4:0]        rd;
        logic [31:0]       rs1_data;                // 只有自定义单元和退休记录用它
        logic [31:0]       rs2_data;                // 要写进存储器的数据
        logic [31:0]       result;                  // X 段算出的结果；CSR 指令是要写进去的数
        logic              ready;                   // result 就是最终结果，可以 forwarding
        logic [31:0]       addr;                    // 地址加法器的结果：访存、跳转、出错的地址
        logic              taken;                   // 跳了
        sys_pkg::cf_kind_t kind;
        logic [31:0]       next_pc;                 // 真正的下一条
        logic [31:0]       pred_next;
        sys_pkg::bp_meta_t meta;
    } m_reg_t;

    x_reg_t x;
    m_reg_t m;
    logic        w_we;                              // M → W
    logic [4:0]  w_rd;
    logic [31:0] w_data;

    // 控制信号：定义在后面，先在这里声明
    logic              d_valid, d_go, x_go, x_ready, m_done, m_ready, m_other_done;
    logic              flush;                       // M 段改向：X、D、前端里的全部作废
    logic [31:0]       flush_pc;
    sys_pkg::why_t     flush_why;
    logic              lsu_active;                  // M 段里是一条要执行的访存指令
    logic              drained;                     // X、M 都空着
    assign drained = !x.valid && !m.valid;

    // ───────────────────────── F1、F2、队列 ─────────────────────────
    sys_pkg::fetched_t   d;
    sys_pkg::bp_update_t bp_up;
    logic                fetch_waiting, ic_inval, ic_inval_done, ev_ic_access, ev_ic_miss;
    fetch #(
        .RESET_PC(RESET_PC), .C_EXT(C_EXT), .BPRED(BPRED), .BTB_ENTRIES(BTB_ENTRIES),
        .PHT_ENTRIES(PHT_ENTRIES), .IC_BYTES(IC_BYTES), .IC_WAYS(IC_WAYS),
        .IC_LINE_BYTES(IC_LINE_BYTES)
    ) u_fetch (
        .clk, .rst, .flush, .flush_pc, .bp_up, .drained (drained && !dbg_halted),
        .inval (ic_inval), .inval_done (ic_inval_done),
        .d_valid, .d, .d_go, .waiting (fetch_waiting),
        .a_valid (ibus_a_valid), .a_ready (ibus_a_ready), .a_addr (ibus_a_addr),
        .a_len (ibus_a_len), .r_valid (ibus_r_valid), .r_ready (ibus_r_ready),
        .r_data (ibus_r_data), .r_err (ibus_r_err), .r_last (ibus_r_last),
        .ev_access (ev_ic_access), .ev_miss (ev_ic_miss)
    );

    // ───────────────────────── D：译码、读寄存器 ─────────────────────────
    sys_pkg::ctrl_t d_ctrl;
    logic [31:0]    d_imm, d_rs1_data, d_rs2_data;
    logic           d_illegal;
    decode #(.M_EXT(M_EXT), .A_EXT(A_EXT), .CUSTOM(CUSTOM)) u_decode (
        .insn (d.insn), .ctrl (d_ctrl), .imm (d_imm), .illegal (d_illegal)
    );

    // 调试单元读寄存器时借用第一个读口，这时流水线是空的，D 段没有人用它
    logic           inject;
    sys_pkg::ctrl_t uop_ctrl;
    logic [31:0]    uop_raw, uop_imm;
    logic [4:0]     uop_rs1, uop_rd;
    regfile u_regs (
        .clk, .we (w_we), .waddr (w_rd), .wdata (w_data),
        .raddr1 (dbg_halted ? uop_rs1 : d.insn[19:15]), .rdata1 (d_rs1_data),
        .raddr2 (d.insn[24:20]), .rdata2 (d_rs2_data)
    );

    // 气泡的来历：改向后的第一个周期一定是改向的账；之后 F2 还在等存储器，就记在取指头上
    logic          just_flushed;
    sys_pkg::why_t front_why, d_why;
    always_ff @(posedge clk) begin
        just_flushed <= flush || rst;
        if (rst)          front_why <= sys_pkg::WHY_SERIAL;
        else if (flush)   front_why <= flush_why;
        else if (d_valid) front_why <= sys_pkg::WHY_FRONT;
    end
    assign d_why = (fetch_waiting && !just_flushed) ? sys_pkg::WHY_FETCH : front_why;

    assign d_go = d_valid && x_ready && !dbg_halted;

    logic [31:0] op1, op2;                          // forwarding 之后的操作数，见 X 段
    always_ff @(posedge clk) begin
        if (rst || flush) begin
            x.valid <= 1'b0;
            x.why   <= rst ? sys_pkg::WHY_SERIAL : flush_why;
        end else if (inject) begin
            x.valid    <= 1'b1;
            x.dbg      <= 1'b1;
            x.raw      <= uop_raw;
            x.ctrl     <= uop_ctrl;
            x.exc      <= 1'b0;
            x.replay   <= 1'b0;
            x.rs1      <= 5'd0;
            x.rs2      <= 5'd0;
            x.rd       <= uop_rd;
            x.rs1_data <= d_rs1_data;
            x.rs2_data <= dbg_cmd.wdata;
            x.imm      <= uop_imm;
        end else if (x_ready) begin
            x.valid <= d_go;
            x.why   <= dbg_halted ? sys_pkg::WHY_SERIAL : d_why;
            if (d_go) begin
                x.dbg       <= 1'b0;
                x.pc        <= d.pc;
                x.raw       <= d.raw;
                x.is32      <= d.is32;
                x.ctrl      <= (d.fault || d.bad_c || d.replay) ? '0 : d_ctrl;
                // replay 的后半条是错的，看起来非法也不能当真
                x.exc       <= !d.replay && (d.fault || d.bad_c || d_illegal);
                x.cause     <= d.fault ? sys_pkg::EXC_FETCH : sys_pkg::EXC_ILLEGAL;
                x.replay    <= d.replay;
                x.rs1       <= d.insn[19:15];
                x.rs2       <= d.insn[24:20];
                x.rd        <= d.insn[11:7];
                x.rs1_data  <= d_rs1_data;
                x.rs2_data  <= d_rs2_data;
                // 取指出错的地址是 pc 或 pc + 2，由 X 段的地址加法器算
                x.imm       <= d.fault ? {30'b0, d.fault_hi, 1'b0} : d_imm;
                x.pred_next <= d.pred_next;
                x.meta      <= d.meta;
            end
        end else begin
            // 在 X 等着的时候，前面的指令照样往下走：它的结果现在不收下，
            // 过一会儿就只在寄存器堆里了，而这条指令读寄存器堆的时候早就过去了
            x.rs1_data <= op1;
            x.rs2_data <= op2;
        end
    end

    // ───────────────────────── X：运算、地址、分支判断 ─────────────────────────
    // forwarding：离得近的优先。M 段的结果如果还没有出来（load、CSR、乘法、原子操作），就只好等
    logic from_m1, from_m2, use_wait;
    assign from_m1  = m.valid && m.ctrl.reg_we && m.rd == x.rs1;
    assign from_m2  = m.valid && m.ctrl.reg_we && m.rd == x.rs2;
    assign op1      = from_m1 ? m.result : (w_we && w_rd == x.rs1) ? w_data : x.rs1_data;
    assign op2      = from_m2 ? m.result : (w_we && w_rd == x.rs2) ? w_data : x.rs2_data;
    assign use_wait = !m.ready && ((from_m1 && x.ctrl.uses_rs1) || (from_m2 && x.ctrl.uses_rs2));

    logic [31:0] alu_y;
    logic        eq, lt, ltu, cond;
    alu u_alu (
        .a (op1), .b (x.ctrl.b_imm ? x.imm : op2), .op (x.ctrl.alu_op),
        .y (alu_y), .eq, .lt, .ltu
    );
    always_comb begin
        case (x.ctrl.funct3)
            3'b000:  cond = eq;
            3'b001:  cond = !eq;
            3'b100:  cond = lt;
            3'b101:  cond = !lt;
            3'b110:  cond = ltu;
            default: cond = !ltu;
        endcase
    end

    // 单独的地址加法器：结果要赶在这个周期末送进 D-cache 的 RAM，不和 ALU 后面的选择器排队
    logic        from_reg, x_taken;
    logic [31:0] agu, x_seq, x_next;
    assign from_reg = x.ctrl.jalr || x.ctrl.load || x.ctrl.store || x.ctrl.atomic;
    assign agu      = (from_reg ? op1 : x.pc) + x.imm;
    assign x_taken  = x.ctrl.jal || x.ctrl.jalr || (x.ctrl.branch && cond);
    assign x_seq    = x.pc + (x.is32 ? 32'd4 : 32'd2);
    assign x_next   = x_taken ? {agu[31:1], 1'b0} : x_seq;

    // 是哪一类转移，预测器要知道。约定俗成：x1、x5 放返回地址，写它们的是 call，跳去它们的是返回
    sys_pkg::cf_kind_t x_kind;
    always_comb begin
        if (x.ctrl.branch)                                             x_kind = sys_pkg::CF_BRANCH;
        else if (x.rd == 5'd1 || x.rd == 5'd5)                         x_kind = sys_pkg::CF_CALL;
        else if (x.ctrl.jalr && (x.rs1 == 5'd1 || x.rs1 == 5'd5))      x_kind = sys_pkg::CF_RETURN;
        else                                                           x_kind = sys_pkg::CF_JUMP;
    end

    // 乘除：流水线乘法的结果到 M 段才有；逐位算的在 X 段等到算完
    logic        md_slow, md_done;
    logic [31:0] md_result, mul_result;
    assign md_slow = x.ctrl.muldiv && (!FAST_MUL || x.ctrl.funct3[2]);
    generate
        if (M_EXT) begin : g_muldiv
            muldiv #(.FAST(FAST_MUL)) u_muldiv (
                .clk, .rst, .op (x.ctrl.funct3), .a (op1), .b (op2),
                .start (x.valid && md_slow && !use_wait), .take (x_go), .kill (flush),
                .done (md_done), .result (md_result),
                .mul_go (x_go && x.ctrl.muldiv), .mul_result
            );
        end else begin : g_no_muldiv
            assign md_done    = 1'b1;
            assign md_result  = 32'd0;
            assign mul_result = 32'd0;
        end
    endgenerate

    logic x_done;
    assign x_done = !use_wait && (!md_slow || md_done);

    // ── 谁走得了 ──
    // D-cache 命不命中，是整个核里最晚知道的事；后面却还有一长串：
    // M 走得了吗 → X 走得了吗 → D 走得了吗。所以不等它：命中、没命中两种可能都先算好，
    // 最后只用它选一次。和进位选择加法器是同一个办法
    logic       way_match;                          // 有一路的 tag 相符
    logic [1:0] lsu_done_if, m_ready_if, x_ready_if;    // [1] 相符，[0] 不相符
    always_comb
        for (int h = 0; h < 2; h++) begin
            m_ready_if[h] = !m.valid || (lsu_active ? lsu_done_if[h] : m_other_done);
            x_ready_if[h] = !x.valid || (x_done && !flush && m_ready_if[h]);
        end
    assign m_ready = m_ready_if[way_match];
    assign x_ready = x_ready_if[way_match];
    assign x_go    = x.valid && x_ready;

    logic m_first;                                  // M 段这条指令是刚进来的
    always_ff @(posedge clk) begin
        m_first <= !rst && x_go;
        if (rst) begin
            m.valid <= 1'b0;
            m.why   <= sys_pkg::WHY_SERIAL;
        end else if (m_ready) begin
            m.valid <= x_go;
            m.why   <= flush ? flush_why : !x.valid ? x.why
                       : use_wait ? sys_pkg::WHY_USE : sys_pkg::WHY_MULDIV;
            if (x_go) begin
                m.dbg       <= x.dbg;
                m.pc        <= x.pc;
                m.raw       <= x.raw;
                m.is32      <= x.is32;
                m.ctrl      <= x.ctrl;
                m.exc       <= x.exc || (!C_EXT && x_taken && agu[1]);  // 没有 C 时目标要对齐到 4
                m.cause     <= x.exc ? x.cause : sys_pkg::EXC_TARGET;
                m.replay    <= x.replay;
                m.rs1       <= x.ctrl.uses_rs1 ? x.rs1 : 5'd0;
                m.rs2       <= x.ctrl.uses_rs2 ? x.rs2 : 5'd0;
                m.rd        <= x.rd;
                m.rs1_data  <= op1;
                m.rs2_data  <= op2;
                m.result    <= (x.ctrl.jal || x.ctrl.jalr) ? x_seq : x.ctrl.auipc ? agu
                               : md_slow ? md_result : alu_y;
                m.ready     <= !(x.ctrl.load || x.ctrl.atomic || x.ctrl.csr || x.ctrl.custom
                                 || (x.ctrl.muldiv && !md_slow));
                m.addr      <= {agu[31:1], agu[0] && !x.ctrl.jalr};
                m.taken     <= x_taken;
                m.kind      <= x_kind;
                m.next_pc   <= x_next;
                m.pred_next <= x.pred_next;
                m.meta      <= x.meta;
            end
        end
    end

    // ───────────────────────── M：提交点 ─────────────────────────
    // 一条指令进 M 的第一个周期，先看要不要被调试请求或中断顶掉；过了这个周期它就一定做完，
    // 于是“读了一半设备又被中断、回来再读一次”这种事不会发生
    logic m_new, take_dbg, take_irq, m_live, m_is_mem;
    logic dbg_want, dbg_no_irq, ebreak_halts, irq_take, irq_wake;
    assign m_new    = m.valid && m_first;
    assign take_dbg = m_new && !m.dbg && dbg_want;
    assign take_irq = m_new && !m.dbg && !dbg_want && irq_take && !dbg_no_irq
                      && m.ctrl.sys != sys_pkg::SYS_WFI;       // wfi 先做完，中断算在下一条头上
    assign m_live   = m.valid && !take_dbg && !take_irq && !m.replay;
    assign m_is_mem = m.ctrl.load || m.ctrl.store || m.ctrl.atomic;

    // ── 访存 ──
    logic        lsu_done, lsu_fault, dc_flush, dc_flush_done;
    logic [3:0]  lsu_cause, log_rmask, log_wmask;
    logic [31:0] lsu_result, log_rdata, log_wdata;
    logic        ev_dc_access, ev_dc_miss, ev_dc_writeback;
    logic        trap;
    assign lsu_active = m_live && m_is_mem;
    lsu #(
        .DC_BYTES(DC_BYTES), .DC_WAYS(DC_WAYS), .DC_LINE_BYTES(DC_LINE_BYTES),
        .DC_WRITEBACK(DC_WRITEBACK), .DC_WBUF(DC_WBUF)
    ) u_lsu (
        .clk, .rst, .x_addr (agu),
        .active (lsu_active), .load (m.ctrl.load), .store (m.ctrl.store), .atomic (m.ctrl.atomic),
        .funct3 (m.ctrl.funct3), .funct5 (m.raw[31:27]), .addr (m.addr), .wdata (m.rs2_data),
        .done (lsu_done), .way_match, .done_if (lsu_done_if), .fault (lsu_fault),
        .cause (lsu_cause), .result (lsu_result), .drop_resv (trap),
        .log_rmask, .log_wmask, .log_rdata, .log_wdata,
        .flush (dc_flush), .flush_done (dc_flush_done),
        .a_valid (dbus_a_valid), .a_ready (dbus_a_ready), .a_addr (dbus_a_addr),
        .a_write (dbus_a_write), .a_len (dbus_a_len),
        .w_valid (dbus_w_valid), .w_ready (dbus_w_ready), .w_data (dbus_w_data),
        .w_strb (dbus_w_strb), .w_last (dbus_w_last),
        .r_valid (dbus_r_valid), .r_ready (dbus_r_ready), .r_data (dbus_r_data),
        .r_err (dbus_r_err), .r_last (dbus_r_last),
        .ev_access (ev_dc_access), .ev_miss (ev_dc_miss), .ev_writeback (ev_dc_writeback)
    );

    // ── 自定义指令 ──  放在提交点上执行：给了 start 就一定退休，单元可以放心地改自己的状态
    logic        custom_done, custom_bad;
    logic [31:0] custom_result;
    generate
        if (CUSTOM) begin : g_custom
            custom_unit u_custom (
                .clk, .rst, .start (m_first && m_live && m.ctrl.custom && !custom_bad),
                .funct3 (m.ctrl.funct3), .funct7 (m.raw[31:25]),
                .rs1 (m.rs1_data), .rs2 (m.rs2_data),
                .done (custom_done), .result (custom_result), .bad (custom_bad)
            );
        end else begin : g_no_custom
            assign custom_done   = 1'b1;
            assign custom_bad    = 1'b1;
            assign custom_result = 32'd0;
        end
    endgenerate

    // ── CSR ──
    logic        csr_bad, csr_writes, csr_commit, tw, mret, commit, resumed;
    logic        exc, dbg_ebreak, dbg_enter, dbg_csr_known;
    logic [1:0]  priv, resume_priv;
    logic [3:0]  irq_cause, exc_cause;
    logic [31:0] csr_rdata, csr_wdata, dbg_csr_rdata, trap_vector, mepc, tval, dpc;
    // csrrs、csrrc 的源是 x0（或立即数 0）时只读不写
    assign csr_writes = m.ctrl.funct3[1:0] == 2'b01 || m.raw[19:15] != 5'd0;
    assign csr_commit = m_live && m.ctrl.csr;
    csr #(.M_EXT(M_EXT), .A_EXT(A_EXT), .C_EXT(C_EXT), .U_MODE(U_MODE)) u_csr (
        .clk, .rst, .num (m.raw[31:20]), .op (m.ctrl.funct3[1:0]), .writes (csr_writes),
        .src (m.result), .commit (csr_commit), .rdata (csr_rdata), .wdata (csr_wdata),
        .bad (csr_bad), .retire (commit && !m.dbg),
        .trap, .trap_irq (take_irq), .trap_cause (take_irq ? irq_cause : exc_cause),
        .trap_pc (m.pc[31:1]), .trap_tval (tval), .trap_vector,
        .mret, .mepc, .priv, .tw, .set_priv (resumed || dbg_enter),
        .new_priv (resumed ? resume_priv : sys_pkg::PRIV_M),
        .irq_software, .irq_timer, .irq_external, .mtime, .irq_wake, .irq_take, .irq_cause
    );

    // ── 异常：前面几级带过来的，加上到这里才看得出来的 ──
    // 一条指令只属于一类，所以这几支互斥；同一条指令上“先出错的先算”由带过来的 m.exc 排在最前面保证
    assign dbg_ebreak = m_live && !m.exc && m.ctrl.sys == sys_pkg::SYS_EBREAK && ebreak_halts;
    assign dbg_enter  = take_dbg || dbg_ebreak;
    always_comb begin
        exc       = 1'b0;
        exc_cause = sys_pkg::EXC_ILLEGAL;
        if (m.exc) begin
            exc       = 1'b1;
            exc_cause = m.cause;
        end else if (m.ctrl.csr) begin
            exc = csr_bad && !dbg_csr_known;
        end else if (m.ctrl.custom) begin
            exc = custom_bad;
        end else if (m_is_mem) begin
            exc       = lsu_active && lsu_fault;
            exc_cause = lsu_cause;
        end else begin
            case (m.ctrl.sys)
                sys_pkg::SYS_ECALL: begin
                    exc       = 1'b1;
                    exc_cause = (priv == sys_pkg::PRIV_M) ? sys_pkg::EXC_ECALL_M
                                                          : sys_pkg::EXC_ECALL_U;
                end
                sys_pkg::SYS_EBREAK: begin
                    exc       = !ebreak_halts;
                    exc_cause = sys_pkg::EXC_BREAKPOINT;
                end
                sys_pkg::SYS_MRET: exc = priv != sys_pkg::PRIV_M;
                sys_pkg::SYS_WFI:  exc = priv != sys_pkg::PRIV_M && tw;
                default: ;
            endcase
        end
    end
    // mtval：非法指令记机器码；ecall、ebreak、中断记 0；其余都是地址加法器算出来的那个地址
    always_comb begin
        case (exc_cause)
            sys_pkg::EXC_ILLEGAL: tval = m.raw;
            sys_pkg::EXC_BREAKPOINT, sys_pkg::EXC_ECALL_M, sys_pkg::EXC_ECALL_U: tval = 32'd0;
            default: tval = m.addr;
        endcase
        if (take_irq) tval = 32'd0;
    end

    // ── fence.i，以及从调试态恢复：先把 D-cache 写回，再作废 I-cache。反过来就可能取到旧指令 ──
    typedef enum logic [1:0] {SYNC_IDLE, SYNC_DATA, SYNC_INSN, SYNC_DONE} sync_t;
    sync_t sync;
    logic  is_fence_i, dbg_resume;
    assign is_fence_i = m_live && !m.exc && m.ctrl.sys == sys_pkg::SYS_FENCE_I;
    always_ff @(posedge clk) begin
        if (rst) sync <= SYNC_IDLE;
        else case (sync)
            SYNC_IDLE: if (is_fence_i || (dbg_resume && drained)) sync <= dbg_resume ? SYNC_DONE : SYNC_DATA;
            SYNC_DATA: if (dc_flush_done) sync <= SYNC_INSN;
            SYNC_INSN: if (ic_inval_done) sync <= SYNC_DONE;
            default:   sync <= SYNC_IDLE;
        endcase
    end
    assign dc_flush = sync == SYNC_DATA;
    assign ic_inval = sync == SYNC_INSN;
    assign resumed  = sync == SYNC_DONE && dbg_resume;

    // ── 做完了没有 ──  要等的只有四种：访存、fence.i、wfi、自定义指令
    always_comb begin
        m_other_done = 1'b1;
        if (m_live && !m.exc) begin
            if (m.ctrl.sys == sys_pkg::SYS_FENCE_I)
                m_other_done = sync == SYNC_DONE;
            else if (m.ctrl.sys == sys_pkg::SYS_WFI)
                m_other_done = exc || irq_wake || dbg_haltreq || dbg_no_irq;
            else if (m.ctrl.custom)
                m_other_done = custom_done || custom_bad;
        end
    end
    assign m_done  = lsu_active ? lsu_done : m_other_done;
    assign commit  = m_live && m_done && !exc && !dbg_ebreak;                    // 生效
    assign trap    = take_irq || (m_live && exc && !m.dbg);
    assign mret    = commit && m.ctrl.sys == sys_pkg::SYS_MRET;

    // ── 改向 ──  条件全部来自寄存器：不等 D-cache 的比较结果，免得从 tag RAM 一路串到取指的 RAM
    logic wrong;
    assign wrong = m_new && m_live && !exc && m.next_pc != m.pred_next && !m.dbg;
    always_comb begin
        flush     = 1'b1;
        flush_pc  = m.next_pc;
        flush_why = sys_pkg::WHY_SERIAL;
        if (resumed)                              flush_pc = dpc;
        else if (dbg_enter)                       flush_pc = m.pc;
        else if (trap)                            flush_pc = trap_vector;
        else if (mret)                            flush_pc = mepc;
        else if (m.valid && m.replay) begin
            flush_pc  = m.pc;
            flush_why = sys_pkg::WHY_BRANCH;
        end
        else if (wrong)                           flush_why = sys_pkg::WHY_BRANCH;
        else if (sync != SYNC_DONE || dbg_resume) flush = 1'b0;     // 剩下的是 fence.i 做完了
    end

    // ── 告诉预测器 ──
    logic is_cf;
    assign is_cf = m.ctrl.branch || m.ctrl.jal || m.ctrl.jalr;
    always_comb begin
        bp_up.valid     = m_new && !take_dbg && !take_irq && !exc && !m.dbg;
        bp_up.is_cf     = is_cf;
        bp_up.kind      = m.kind;
        bp_up.taken     = m.taken;
        bp_up.wrong     = wrong || m.replay;
        // 分支记在它最后半个字的名下；replay 要抹的是前半条所在的字
        bp_up.last_half = m.pc + {30'b0, m.is32 && !m.replay, 1'b0};
        bp_up.target    = m.next_pc;
        bp_up.link      = m.result;                                 // call 写进 rd 的就是它
        bp_up.meta      = m.meta;
    end

    // ───────────────────────── W：写回 ─────────────────────────
    logic [31:0] m_value;
    assign m_value = m_is_mem ? lsu_result
                     : m.ctrl.csr ? (dbg_csr_known ? dbg_csr_rdata : csr_rdata)
                     : m.ctrl.custom ? custom_result
                     : m.ready ? m.result : mul_result;
    always_ff @(posedge clk) begin
        w_we   <= !rst && commit && m.ctrl.reg_we;
        w_rd   <= m.rd;
        w_data <= m_value;
    end

    // ───────────────────────── 调试单元 ─────────────────────────
    generate
        if (DEBUG) begin : g_debug
            debug #(.C_EXT(C_EXT)) u_debug (
                .clk, .rst, .haltreq (dbg_haltreq), .resumereq (dbg_resumereq),
                .halted (dbg_halted),
                .cmd_valid (dbg_cmd_valid), .cmd_ready (dbg_cmd_ready), .cmd (dbg_cmd),
                .rsp_valid (dbg_rsp_valid), .rsp_data (dbg_rsp_data), .rsp_err (dbg_rsp_err),
                .m_pc (m.pc), .priv, .want_halt (dbg_want), .ebreak_halts, .no_irq (dbg_no_irq),
                .enter (dbg_enter), .enter_ebreak (dbg_ebreak),
                .stepped ((commit || trap) && !m.dbg),
                .resume (dbg_resume), .resumed, .dpc, .resume_priv,
                .drained, .inject, .uop_ctrl, .uop_raw, .uop_imm, .uop_rs1, .uop_rd,
                .uop_done (m.valid && m.dbg && m_done), .uop_data (m_value), .uop_err (exc),
                .num (m.raw[31:20]), .csr_we (csr_commit && csr_writes), .csr_wdata,
                .csr_known (dbg_csr_known), .csr_rdata (dbg_csr_rdata)
            );
        end else begin : g_no_debug
            assign dbg_halted    = 1'b0;
            assign dbg_cmd_ready = 1'b0;
            assign dbg_rsp_valid = 1'b0;
            assign dbg_rsp_data  = 32'd0;
            assign dbg_rsp_err   = 1'b0;
            assign dbg_want      = 1'b0;
            assign ebreak_halts  = 1'b0;
            assign dbg_no_irq    = 1'b0;
            assign dbg_resume    = 1'b0;
            assign dpc           = 32'd0;
            assign resume_priv   = sys_pkg::PRIV_M;
            assign inject        = 1'b0;
            assign uop_ctrl      = '0;
            assign uop_raw       = 32'd0;
            assign uop_imm       = 32'd0;
            assign uop_rs1       = 5'd0;
            assign uop_rd        = 5'd0;
            assign dbg_csr_known = 1'b0;
            assign dbg_csr_rdata = 32'd0;
        end
    endgenerate

    // ───────────────────────── 观察用的输出，不影响功能 ─────────────────────────
    logic saw_branch, saw_jump, saw_ret, dc_access, m_waits_mem, m_waits_unit;
    assign saw_branch = bp_up.valid && m.ctrl.branch;
    assign saw_ret    = bp_up.valid && m.ctrl.jalr && m.kind == sys_pkg::CF_RETURN;
    assign saw_jump   = bp_up.valid && (m.ctrl.jal || m.ctrl.jalr) && !saw_ret;
    assign dc_access  = DC_BYTES != 0 && m.addr[31];
    assign m_waits_mem  = lsu_active && !lsu_done;
    assign m_waits_unit = m_live && m.ctrl.custom && !m_done;
    always_ff @(posedge clk) begin
        perf.retire <= commit && !m.dbg;
        perf.stall  <= !(commit && !m.dbg);
        if (!m.valid)          perf.why <= m.why;
        else if (m_waits_mem)  perf.why <= dc_access ? sys_pkg::WHY_DATA : sys_pkg::WHY_BUS;
        else if (m.replay)     perf.why <= sys_pkg::WHY_BRANCH;
        else if (m_waits_unit) perf.why <= sys_pkg::WHY_MULDIV;
        else                   perf.why <= sys_pkg::WHY_SERIAL;
        perf.branch       <= saw_branch;
        perf.branch_wrong <= saw_branch && wrong;
        perf.jump         <= saw_jump;
        perf.jump_wrong   <= saw_jump && wrong;
        perf.ret          <= saw_ret;
        perf.ret_wrong    <= saw_ret && wrong;
        perf.ic_access    <= ev_ic_access;
        perf.ic_miss      <= ev_ic_miss;
        perf.dc_access    <= ev_dc_access;
        perf.dc_miss      <= ev_dc_miss;
        perf.dc_writeback <= ev_dc_writeback;
        if (rst) begin
            perf.retire <= 1'b0;
            perf.stall  <= 1'b0;
        end
    end

    // 退休记录：一条指令离开 M 时交一份。中断入口打一个记号，交给 handler 的第一条指令
    logic       intr_mark;
    logic [3:0] intr_cause;
    logic       log_it;
    assign log_it = m_live && m_done && !m.dbg && !dbg_ebreak;
    always_ff @(posedge clk) begin
        if (rst)           intr_mark <= 1'b0;
        else if (take_irq) intr_mark <= 1'b1;
        else if (log_it)   intr_mark <= 1'b0;
        if (take_irq) intr_cause <= irq_cause;

        ret.valid     <= !rst && log_it;
        ret.pc        <= m.pc;
        ret.insn      <= m.raw;
        ret.next_pc   <= trap ? trap_vector : mret ? mepc : m.next_pc;
        ret.rs1       <= m.rs1;
        ret.rs1_data  <= m.ctrl.uses_rs1 ? m.rs1_data : 32'd0;
        ret.rs2       <= m.rs2;
        ret.rs2_data  <= m.ctrl.uses_rs2 ? m.rs2_data : 32'd0;
        ret.rd        <= (commit && m.ctrl.reg_we) ? m.rd : 5'd0;
        ret.rd_data   <= (commit && m.ctrl.reg_we) ? m_value : 32'd0;
        ret.mem_addr  <= m.addr;
        ret.mem_rmask <= (commit && m_is_mem) ? log_rmask : 4'b0;
        ret.mem_wmask <= (commit && m_is_mem) ? log_wmask : 4'b0;
        ret.mem_rdata <= log_rdata;
        ret.mem_wdata <= log_wdata;
        ret.trap      <= trap;
        ret.intr      <= intr_mark;
        ret.cause     <= trap ? {28'b0, exc_cause} : intr_mark ? {1'b1, 27'b0, intr_cause} : 32'd0;
    end
endmodule
