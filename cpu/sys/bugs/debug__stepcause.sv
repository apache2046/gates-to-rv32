// 调试单元（处理器这一侧）。寄存器的含义照 RISC-V 调试规范 1.0 的 Sdext、Sdtrig 两章。
//
// 停住处理器就像一次中断，只是不去 mtvec：M 段的指令不执行，它的地址记进 dpc，后面的全部作废。
// 停住以后从命令口接受命令。每条命令翻译成一个微操作，直接放进 X 段，走普通指令的路：
//   读写寄存器像 addi，读写 CSR 像 csrrw，读写存储器像 lw / sw，所以看到的内容和程序看到的一样，
//   包括还留在 D-cache 里没写回的数据。出错不会引发 trap，只在应答里报告。
// 恢复运行之前，由 core_sys 自动做一遍 fence.i：调试器可能刚往代码里写过断点。
//
// 和规范不同的一处：触发器的寄存器只有调试器能访问，M 态程序访问它们是非法指令
// （规范要求允许 M 态访问）。
// 这样有没有调试单元，程序看到的处理器都一样。
module debug #(
    parameter bit C_EXT = 1'b1
) (
    input  logic               clk,
    input  logic               rst,
    // ── 外面 ──
    input  logic               haltreq,             // 电平：请停下
    input  logic               resumereq,           // 脉冲：继续运行
    output logic               halted,
    input  logic               cmd_valid,
    output logic               cmd_ready,
    input  sys_pkg::dbg_cmd_t  cmd,
    output logic               rsp_valid,           // 一个周期的脉冲
    output logic [31:0]        rsp_data,
    output logic               rsp_err,
    // ── 要不要停：对 M 段的指令，在它的第一个周期判断 ──
    input  logic [31:0]        m_pc,
    input  logic [1:0]         priv,
    output logic               want_halt,           // 不要执行 M 段这条，停下
    output logic               ebreak_halts,        // 现在这个特权级里，ebreak 是停下而不是异常
    output logic               no_irq,              // 单步时不响应中断
    input  logic               enter,               // 这个周期停住
    input  logic               enter_ebreak,        //   是因为 ebreak
    input  logic               stepped,             // 一条指令提交了，或者进了 trap
    // ── 恢复 ──
    output logic               resume,              // 一直为 1，直到 resumed
    input  logic               resumed,
    output logic [31:0]        dpc,
    output logic [1:0]         resume_priv,
    // ── 微操作 ──
    input  logic               drained,             // 流水线是空的
    output logic               inject,              // 这个周期把下面这个微操作放进 X 段
    output sys_pkg::ctrl_t     uop_ctrl,
    output logic [31:0]        uop_raw,
    output logic [31:0]        uop_imm,
    output logic [4:0]         uop_rs1,             // 读寄存器命令：借用 D 段的读口
    output logic [4:0]         uop_rd,
    input  logic               uop_done,
    input  logic [31:0]        uop_data,
    input  logic               uop_err,
    // ── 只有调试器能访问的 CSR ──
    input  logic [11:0]        num,
    input  logic               csr_we,
    input  logic [31:0]        csr_wdata,
    output logic               csr_known,
    output logic [31:0]        csr_rdata
);
    // dcsr：只实现有意义的几位
    logic       ebreakm, ebreaku, step;
    logic [2:0] cause;
    logic [1:0] prv;
    localparam logic [2:0] CAUSE_EBREAK = 3'd1, CAUSE_TRIGGER = 3'd2, CAUSE_HALTREQ = 3'd3,
                           CAUSE_STEP = 3'd4;

    // 两个触发器：执行到 tdata2 这个地址就停。只支持 mcontrol 里 execute、address、equal 这一种用法
    logic              tselect;
    logic [1:0]        t_dmode, t_m, t_u, t_exec, t_hit;
    logic [1:0][31:0]  t_addr;
    always_comb
        for (int i = 0; i < 2; i++)
            t_hit[i] = t_dmode[i] && t_exec[i] && t_addr[i] == m_pc
                       && (priv == sys_pkg::PRIV_M ? t_m[i] : t_u[i]);

    // ── 停下的理由。按规范的优先次序：外部请求、触发器、（ebreak）、单步 ──
    // 单步停在新地址上时，那里的触发器还不算触发：指令还没有要执行，所以 step_done 压过触发器
    logic       step_done;
    logic [2:0] halt_cause;
    assign want_halt    = !halted && (haltreq || step_done || t_hit != 2'b00);
    assign halt_cause   = enter_ebreak ? CAUSE_EBREAK : haltreq ? CAUSE_HALTREQ
                          : t_hit != 2'b00 ? CAUSE_TRIGGER : CAUSE_STEP;
    assign ebreak_halts = (priv == sys_pkg::PRIV_M) ? ebreakm : ebreaku;
    assign no_irq       = step || halted;

    // ── 命令 ──
    logic busy;                                     // 有一个微操作还在流水线里
    logic read_gpr, is_mem;
    assign cmd_ready = halted && !busy && !resume && drained;
    assign inject    = cmd_valid && cmd_ready;
    assign is_mem    = cmd.kind == sys_pkg::DBG_MEM;
    assign read_gpr  = cmd.kind == sys_pkg::DBG_GPR && !cmd.write;
    always_comb begin
        uop_ctrl        = '0;
        uop_ctrl.b_imm  = 1'b1;
        uop_ctrl.alu_op = read_gpr ? sys_pkg::ALU_ADD : sys_pkg::ALU_B;     // rs1 + 0，或者立即数
        uop_ctrl.reg_we = cmd.kind == sys_pkg::DBG_GPR && cmd.write && cmd.addr[4:0] != 5'd0;
        uop_ctrl.csr    = cmd.kind == sys_pkg::DBG_CSR;
        uop_ctrl.load   = is_mem && !cmd.write;
        uop_ctrl.store  = is_mem && cmd.write;
        // 存储器：读用 lbu、lhu、lw，写用 sb、sh、sw。CSR：写用 csrrw；读用 csrrs，源是 x0
        uop_ctrl.funct3 = is_mem ? {!cmd.write && cmd.size != 2'd2, cmd.size}
                          : cmd.write ? 3'b001 : 3'b010;
        uop_raw = {cmd.addr[11:0], 5'd0, uop_ctrl.funct3, 5'd0, sys_pkg::OP_SYSTEM};
        uop_imm = is_mem ? cmd.addr : read_gpr ? 32'd0 : cmd.wdata;
        uop_rs1 = read_gpr ? cmd.addr[4:0] : 5'd0;
        uop_rd  = cmd.addr[4:0];
    end

    always_ff @(posedge clk) begin
        rsp_valid <= 1'b0;
        if (rst) begin
            halted    <= 1'b0;
            busy      <= 1'b0;
            resume    <= 1'b0;
            step_done <= 1'b0;
        end else begin
            if (enter) begin
                halted    <= 1'b1;
                step_done <= 1'b0;
            end else if (stepped && step && !halted) step_done <= 1'b1;
            if (resumereq && halted) resume <= 1'b1;
            if (resumed) begin
                resume <= 1'b0;
                halted <= 1'b0;
            end
            if (inject) busy <= 1'b1;
            if (uop_done) begin
                busy      <= 1'b0;
                rsp_valid <= 1'b1;
                rsp_data  <= uop_data;
                rsp_err   <= uop_err;
            end
        end
    end

    // ── CSR ──
    always_comb begin
        csr_known = halted;
        case (num)
            12'h7B0: csr_rdata = {4'd4, 12'b0, ebreakm, 2'b0, ebreaku, 3'b0, cause, 1'b0, 1'b1,
                                  1'b0, step, prv};
            12'h7B1: csr_rdata = dpc;
            12'h7A0: csr_rdata = {31'b0, tselect};
            12'h7A1: csr_rdata = {4'd2, t_dmode[tselect], 14'b0, t_dmode[tselect], 5'b0,
                                  t_m[tselect], 2'b0, t_u[tselect], t_exec[tselect], 2'b0};
            12'h7A2: csr_rdata = t_addr[tselect];
            12'h7A4: csr_rdata = 32'h0100_0004;             // tinfo：规范 1.0；只支持第 2 类触发器
            default: begin csr_rdata = 32'd0; csr_known = 1'b0; end
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            {ebreakm, ebreaku, step} <= 3'b0;
            cause   <= 3'd0;
            prv     <= sys_pkg::PRIV_M;
            tselect <= 1'b0;
            t_dmode <= 2'b0;
            t_exec  <= 2'b0;
        end else if (enter) begin
            cause <= halt_cause;
            prv   <= priv;
            dpc   <= m_pc;
        end else if (csr_we && csr_known) begin
            case (num)
                12'h7B0: begin
                    ebreakm <= csr_wdata[15];
                    ebreaku <= csr_wdata[12];
                    step    <= csr_wdata[2];
                    prv     <= csr_wdata[1:0];
                end
                12'h7B1: dpc     <= {csr_wdata[31:2], csr_wdata[1] && C_EXT, 1'b0};
                12'h7A0: tselect <= csr_wdata[0];
                12'h7A1: begin                          // action 只支持“进调试态”，要求 dmode = 1
                    t_dmode[tselect] <= csr_wdata[27];
                    t_m[tselect]     <= csr_wdata[6];
                    t_u[tselect]     <= csr_wdata[3];
                    t_exec[tselect]  <= csr_wdata[2];
                end
                12'h7A2: t_addr[tselect] <= csr_wdata;
                default: ;
            endcase
        end
    end
    assign resume_priv = prv;
endmodule
