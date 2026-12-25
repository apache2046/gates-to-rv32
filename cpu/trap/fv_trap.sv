// 形式验证的第二份环境，专管 trap：SYSTEM 指令随便取，三根中断线随时升起、落下。
// 第一份（../tb/fv_core.sv）不许取 CSR 指令，中断于是始终关着，trap 的电路有一大半走不到。这里补上那一半。
//
// 做法：在旁边照手册另记一份 CSR（m_ 打头的），只看退休口就能推着它往前走。
// 每退休一条指令，先用它算出“应当怎样”，和处理器报告的比，再按这条指令更新它。
`ifndef CORE
`define CORE core_trap
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module fv_trap (
    input logic        clk,
    input logic        rst,
    input logic [31:0] imem_rdata,          // 取到的指令：任意 32 位
    input logic [31:0] dmem_rdata,          // 读到的数据：任意 32 位
    input logic        irq_software,        // 中断请求：任意时刻来，任意时刻走
    input logic        irq_timer,
    input logic        irq_external,
    input logic [63:0] mtime
);
    logic            halt, illegal, dmem_re;
    logic [31:0]     imem_addr, dmem_addr, dmem_wdata;
    logic [3:0]      dmem_wstrb;
    rv_pkg::retire_t ret;

    `CORE #(.RESET_PC(32'd0) `CORE_PARAMS) dut (.*);

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

`ifndef ALL_INSNS
    // 运算和分支各留一种就够了，其余的由第一份环境管。指令的种类少，求解器才走得远
    logic [6:0] op;
    logic [2:0] fun;
    assign op  = imem_rdata[6:0];
    assign fun = imem_rdata[14:12];
    always @(posedge clk)
        assume (op == rv_pkg::OP_SYSTEM || (op == rv_pkg::OP_IMM && fun == 3'b000) || op == rv_pkg::OP_JAL
                || (op == rv_pkg::OP_BRANCH && fun == 3'b000) || (op == rv_pkg::OP_LOAD && fun == 3'b010)
                || (op == rv_pkg::OP_STORE && fun == 3'b010) || imem_rdata == 32'hFFFF_FFFF);
`endif

    // ───────────────── 旁边的这一份 CSR ─────────────────
    logic        m_mie, m_mpie;                                       // mstatus 的两位
    logic [2:0]  m_en;                                                // mie 的三位：外部、定时器、软件
    logic [31:0] m_tvec, m_scratch, m_epc, m_cause, m_tval;
    logic        have_prev = 1'b0;
    logic [31:0] prev_next;                                           // 上一条说“接下来该去哪里”

    // ── ① 中断：先进 trap，再执行 handler 的第一条。s_ 是这条指令执行之前的状态 ──
    logic        s_mie, s_mpie;
    logic [31:0] s_epc, s_cause, s_tval, entry;
    logic [2:0]  lines;
    logic [4:0]  num;
    assign lines   = {irq_external, irq_timer, irq_software};
    assign num     = ret.cause[4:0];
    assign entry   = {m_tvec[31:2], 2'b00} + (m_tvec[0] ? {25'b0, num, 2'b00} : 32'd0);
    assign s_mie   = ret.intr ? 1'b0      : m_mie;
    assign s_mpie  = ret.intr ? m_mie     : m_mpie;
    assign s_epc   = ret.intr ? prev_next : m_epc;                    // 被打断的，正是接下来该执行的那一条
    assign s_cause = ret.intr ? ret.cause : m_cause;
    assign s_tval  = ret.intr ? 32'd0     : m_tval;

    // ── ② 这条指令应当做什么 ──
    logic        b_legal, b_halt, b_uses1, b_uses2;                   // 普通指令：照 RV32I 的规范
    logic [4:0]  b_rd;
    logic [31:0] b_data, b_next, b_addr, b_wdata;
    logic [3:0]  b_rmask, b_wmask;
    rv_spec spec (
        .pc (ret.pc), .insn (ret.insn), .rs1_data (ret.rs1_data), .rs2_data (ret.rs2_data), .mem_rdata (ret.mem_rdata),
        .legal (b_legal), .halt (b_halt), .uses_rs1 (b_uses1), .uses_rs2 (b_uses2), .rd (b_rd), .rd_data (b_data),
        .next_pc (b_next), .mem_addr (b_addr), .mem_rmask (b_rmask), .mem_wmask (b_wmask), .mem_wdata (b_wdata)
    );

    logic        is_csr, is_mret, is_wfi, is_ecall, writes, exists, modeled;
    logic [11:0] csr;
    logic [31:0] old, src, now;
    assign is_csr   = ret.insn[6:0] == rv_pkg::OP_SYSTEM && ret.insn[13:12] != 2'b00;
    assign is_mret  = ret.insn == 32'h3020_0073;
    assign is_wfi   = ret.insn == 32'h1050_0073;
    assign is_ecall = ret.insn == 32'h0000_0073;
    assign csr      = ret.insn[31:20];
    assign writes   = ret.insn[13:12] == 2'b01 || ret.insn[19:15] != 5'd0;
    always_comb begin
        exists  = 1'b1;                                               // 有这个 CSR
        modeled = 1'b1;                                               // 它的值这里也算得出来
        case (csr)
            12'h300: old = {19'b0, 2'b11, 3'b0, s_mpie, 3'b0, s_mie, 3'b0};
            12'h301: old = 32'h4000_0100;
            12'h304: old = {20'b0, m_en[2], 3'b0, m_en[1], 3'b0, m_en[0], 3'b0};
            12'h305: old = m_tvec;
            12'h340: old = m_scratch;
            12'h341: old = s_epc;
            12'h342: old = s_cause;
            12'h343: old = s_tval;
            12'h310, 12'hF11, 12'hF12, 12'hF13, 12'hF14, 12'hF15: old = 32'd0;
            default: begin                                            // mip、计数器和时间：只管有没有，不管值
                old     = 32'd0;
                modeled = 1'b0;
                exists  = csr == 12'h344 || (csr[11:8] == 4'hB && csr[6:5] == 2'b00 && csr[4:0] != 5'd1)
                          || (csr >= 12'hC00 && csr <= 12'hC02) || (csr >= 12'hC80 && csr <= 12'hC82)
                          || (csr >= 12'h323 && csr <= 12'h33F);
            end
        endcase
        src = ret.insn[14] ? {27'b0, ret.insn[19:15]} : ret.rs1_data;
        now = (ret.insn[13:12] == 2'b01) ? src : (ret.insn[13:12] == 2'b10) ? (old | src) : (old & ~src);
    end

    logic        s_ok, bad_mem, bad_pc, x_trap;                       // x_ 是“应当”
    logic [31:0] x_cause, x_tval, x_next;
    assign s_ok    = b_legal || is_mret || is_wfi || (is_csr && exists && !(writes && csr[11:10] == 2'b11));
    assign bad_mem = (b_rmask[3] || b_wmask[3]) && b_addr[1:0] != 2'b00 || (b_rmask[1] || b_wmask[1]) && b_addr[0];
    assign bad_pc  = b_legal && b_next[1:0] != 2'b00;
    assign x_trap  = !s_ok || bad_mem || bad_pc;                      // ecall 不在 s_ok 里，所以也算
    assign x_cause = is_ecall ? 32'd11 : !s_ok ? 32'd2 : bad_pc ? 32'd0 : (b_wmask != 4'd0) ? 32'd6 : 32'd4;
    assign x_tval  = is_ecall ? 32'd0  : !s_ok ? ret.insn : bad_pc ? b_next : b_addr;
    assign x_next  = x_trap ? {m_tvec[31:2], 2'b00} : is_mret ? s_epc : b_legal ? b_next : ret.pc + 32'd4;

    // ── ③ 核对 ──
    logic       held;                                                 // 从上一条退休起，请求一直在，而且一直开着
    logic [2:0] held_k;                                               // 同一句话，外部、定时器、软件各记各的
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            t_pc:    assert (ret.pc == (!have_prev ? 32'd0 : !ret.intr ? prev_next : !ret.trap ? entry : ret.pc));
            t_trap:  assert (ret.trap == x_trap);
            t_cause: assert (!ret.trap || ret.cause == x_cause);
            t_next:  assert (ret.next_pc == x_next);                  // handler 的入口、mepc、下一条
            if (ret.trap)
                t_clean: assert (ret.rd == 5'd0 && ret.mem_rmask == 4'd0 && ret.mem_wmask == 4'd0);
            else if (b_legal)
                t_rd:    assert (ret.rd == b_rd && ret.rd_data == b_data);
            else if (is_csr && modeled)
                t_csr:   assert (ret.rd == ret.insn[11:7] && (ret.rd == 5'd0 || ret.rd_data == old));
            if (ret.intr) begin
                t_open:  assert (m_mie);                              // 总开关关着，不许响应
                if (!ret.trap) begin
                    t_which: assert (ret.cause[31] && ((num == 5'd11 && m_en[2]) || (num == 5'd7 && m_en[1]) || (num == 5'd3 && m_en[0])));
                    t_prio:  assert ((!held_k[2] || num == 5'd11) && !(held_k[0] && num == 5'd7));      // 外部的最急，软件的比定时器急
                end
            end
            if (held && !b_halt)
                t_must:  assert (ret.intr);                           // 请求一直在、开关一直开着：下一条就必须是 handler
        end
    end

    // ── ④ 按这条指令更新 ──
    logic        n_mie;
    logic [2:0]  n_en;
    always_comb begin
        n_mie = ret.trap ? 1'b0 : is_mret ? s_mpie : (is_csr && writes && csr == 12'h300) ? now[3] : s_mie;
        n_en  = (!ret.trap && is_csr && writes && csr == 12'h304) ? {now[11], now[7], now[3]} : m_en;
    end
    always_ff @(posedge clk) begin
        if (rst) begin
            {m_mie, m_mpie, m_en, held, held_k, have_prev} <= '0;
            {m_tvec, m_scratch, m_epc, m_cause, m_tval} <= '0;
        end else if (ret.valid) begin
            have_prev <= 1'b1;
            prev_next <= ret.next_pc;
            m_mie     <= n_mie;
            m_en      <= n_en;
            m_mpie    <= ret.trap ? s_mie  : is_mret ? 1'b1 : (is_csr && writes && csr == 12'h300) ? now[7] : s_mpie;
            m_epc     <= ret.trap ? ret.pc : (is_csr && writes && csr == 12'h341) ? {now[31:2], 2'b00}      : s_epc;
            m_cause   <= ret.trap ? x_cause : (is_csr && writes && csr == 12'h342) ? now : s_cause;
            m_tval    <= ret.trap ? x_tval  : (is_csr && writes && csr == 12'h343) ? now : s_tval;
            if (!ret.trap && is_csr && writes && csr == 12'h305) m_tvec    <= {now[31:2], 1'b0, now[0]};
            if (!ret.trap && is_csr && writes && csr == 12'h340) m_scratch <= now;
            held      <= n_mie && (lines & n_en) != 3'b000;
            held_k    <= n_mie ? lines & n_en : 3'b000;
        end else begin
            held      <= held && (lines & m_en) != 3'b000;
            held_k    <= held_k & lines & m_en;
        end
    end

    // ── ⑤ 总线：每碰一次存储器，都要有一条指令认账。被中断顶掉的读写不许偷偷发生（对设备来说，多读一次就是错）──
    logic did_write = 1'b0, did_read = 1'b0;
    always_ff @(posedge clk) begin
        did_write <= !rst && dmem_wstrb != 4'd0;
        did_read  <= !rst && dmem_re;
    end
    always @(posedge clk) begin
        if (!rst) begin
            t_write: assert (did_write == (ret.valid && ret.mem_wmask != 4'd0));
            t_read:  assert (did_read  == (ret.valid && ret.mem_rmask != 4'd0));
        end
    end

    // ── ⑥ 寄存器：任选一个来盯，读到的一定是最近一次写进去的值，不管中间进出过几次 trap ──
    (* anyconst *) logic [4:0] watch;
    logic        seen = 1'b0;
    logic [31:0] shadow;
    always_ff @(posedge clk) begin
        if (rst) seen <= 1'b0;
        else if (ret.valid && ret.rd == watch && watch != 5'd0) begin
            seen   <= 1'b1;
            shadow <= ret.rd_data;
        end
    end
    always @(posedge clk) begin
        if (!rst && ret.valid && !ret.trap && seen) begin
            t_reg1: assert (ret.rs1 != watch || ret.rs1_data == shadow);
            t_reg2: assert (ret.rs2 != watch || ret.rs2_data == shadow);
        end
    end

    // ── 覆盖：这些情形在本环境里真的走得到 ──
    logic was_intr = 1'b0;
    always_ff @(posedge clk) if (rst) was_intr <= 1'b0; else if (ret.valid && ret.intr) was_intr <= 1'b1;
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            c_intr:     cover (ret.intr);
            c_vector:   cover (ret.intr && !ret.trap && m_tvec[0] && num == 5'd11);
            c_back:     cover (was_intr && is_mret);                  // 进了中断，又返回了
            c_again:    cover (was_intr && is_mret && held);          // 返回的时候又有一个在等
            c_mis_pc:   cover (ret.trap && ret.cause == 32'd0);
        end
    end
endmodule
