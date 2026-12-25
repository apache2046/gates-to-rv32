// 一个槽的 EX 段：选操作数、ALU、判断分支。和单发射流水线的 EX 完全一样，例化两份就是双发射的 EX
module ex_slot (
    // verilator lint_off UNUSEDSIGNAL
    input  id_ex_t      x,                   // 这个槽里的指令（里面的两个操作数不看，看下面这两个）
    // verilator lint_on UNUSEDSIGNAL
    input  logic [31:0] rs1_data,            // 经过 forwarding 之后的操作数
    input  logic [31:0] rs2_data,
    output ex_mem_t     y,                   // 交给 EX/MEM 寄存器的内容
    output logic        cf,                  // 这是一条分支或跳转
    output logic        taken,               // 它要跳
    output logic [31:0] next_pc,             // 真正的下一条指令的地址
    output logic        wrong                // 和取指时猜的不一样
);
    logic [31:0] alu_a, alu_b, alu_y, pc4;
    assign pc4 = x.pc + 32'd4;

    always_comb begin
        case (x.ctrl.a_sel)
            rv_pkg::A_PC:   alu_a = x.pc;
            rv_pkg::A_ZERO: alu_a = 32'd0;
            default:        alu_a = rs1_data;
        endcase
    end
    assign alu_b = (x.ctrl.b_sel == rv_pkg::B_IMM) ? x.imm : rs2_data;

    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(x.ctrl.alu_op)), .y (alu_y));

    // ── 分支 ──
    logic [2:0] funct3;
    logic       eq, lt, ltu, cond;
    assign funct3 = x.insn[14:12];
    assign eq     = (rs1_data == rs2_data);
    assign lt     = ($signed(rs1_data) < $signed(rs2_data));
    assign ltu    = (rs1_data < rs2_data);
    always_comb begin
        case (funct3)
            3'b000:  cond = eq;
            3'b001:  cond = !eq;
            3'b100:  cond = lt;
            3'b101:  cond = !lt;
            3'b110:  cond = ltu;
            default: cond = !ltu;
        endcase
    end

    logic [31:0] target;
    assign target  = {alu_y[31:1], alu_y[0] && !x.ctrl.jalr};
    assign cf      = x.valid && (x.ctrl.branch || x.ctrl.jump);
    assign taken   = x.ctrl.jump || (x.ctrl.branch && cond);
    assign next_pc = taken ? target : pc4;
    assign wrong   = x.valid && next_pc != x.pred_next;     // 不管是什么指令都核对：猜错只会慢，不会错

    // ── 交给下一段 ──
    always_comb begin
        y            = '0;
        y.valid      = x.valid;
        y.pc         = x.pc;
        y.ctrl       = x.ctrl;
        y.muldiv     = x.muldiv;
        y.sys        = x.sys;
        y.csr_addr   = x.insn[31:20];
        y.rd         = x.insn[11:7];
        y.funct3     = funct3;
        y.store_data = rs2_data;
        if (x.sys.csr)                               y.result = x.sys.csr_imm ? {27'b0, x.insn[19:15]} : rs1_data;
        else if (x.ctrl.wb_sel == rv_pkg::WB_PC4)    y.result = pc4;
        else                                         y.result = alu_y;
        if (taken && target[1]) begin                // 在 EX 段才看得出来的异常：跳转的目标不是 4 的倍数
            y.sys.exc   = 1'b1;
            y.sys.cause = 4'd0;
            y.sys.tval  = target;
        end
        // 退休记录的前一半
        y.ret.pc       = x.pc;
        y.ret.insn     = x.insn;
        y.ret.next_pc  = x.ctrl.halt ? x.pc : next_pc;
        y.ret.rs1      = x.ctrl.uses_rs1 ? x.insn[19:15] : 5'd0;
        y.ret.rs1_data = x.ctrl.uses_rs1 ? rs1_data : 32'd0;
        y.ret.rs2      = x.ctrl.uses_rs2 ? x.insn[24:20] : 5'd0;
        y.ret.rs2_data = x.ctrl.uses_rs2 ? rs2_data : 32'd0;
    end
endmodule
