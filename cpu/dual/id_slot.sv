// 一个槽的 ID 段：翻译一条指令。RV32I 的部分还是 common/decoder.sv，这里补上乘除、CSR 和异常
module id_slot #(
    parameter bit EBREAK_HALTS = 1'b1        // 小地图里 ebreak 停机；大地图里它是断点异常
) (
    input  logic   valid,                    // 这个槽里真的有一条指令
    input  fetch_t f,
    output id_ex_t d,                        // 译码结果。两个操作数由外面从寄存器堆填进来
    output pick_t  p                         // 配对时要看的几样
);
    rv_pkg::ctrl_t ctrl;
    logic [31:0]   imm;
    decoder u_dec (.insn (f.insn), .ctrl, .imm);

    // common 里的译码器只认得 RV32I 和 ebreak，下面这些它一律报“非法”。在这里把它们认出来
    logic [6:0] opcode;
    logic [2:0] funct3;
    logic       is_muldiv, is_csr, is_ecall, is_mret, is_wfi;
    assign opcode    = f.insn[6:0];
    assign funct3    = f.insn[14:12];
    assign is_muldiv = (opcode == rv_pkg::OP_REG) && (f.insn[31:25] == 7'b0000001);
    assign is_csr    = (opcode == rv_pkg::OP_SYSTEM) && (funct3[1:0] != 2'b00);
    assign is_ecall  = (f.insn == 32'h0000_0073);
    assign is_mret   = (f.insn == 32'h3020_0073);
    assign is_wfi    = (f.insn == 32'h1050_0073);

    always_comb begin
        d              = '0;
        d.valid        = valid;
        d.pc           = f.pc;
        d.insn         = f.insn;
        d.pred_next    = f.pred_next;
        d.ctrl         = ctrl;
        d.imm          = imm;
        d.ctrl.illegal = 1'b0;                                   // 非法指令走异常，不再让处理器停下
        if (f.fault) begin                                       // 取指访问错误
            d.ctrl      = '0;
            d.sys.exc   = 1'b1;
            d.sys.cause = 4'd1;
            d.sys.tval  = f.pc;
        end else if (is_muldiv) begin
            d.muldiv    = 1'b1;                                  // 操作数和目的寄存器同 R 型，译码器已经填好
        end else if (is_csr) begin
            d.ctrl.reg_we   = 1'b1;                              // rd = CSR 的旧值
            d.ctrl.uses_rs1 = !funct3[2];                        // 带 i 的三条，rs1 那 5 位是立即数
            d.sys.csr       = 1'b1;
            d.sys.csr_op    = funct3[1:0];
            d.sys.csr_imm   = funct3[2];
            d.sys.csr_wen   = (funct3[1:0] == 2'b01) || (f.insn[19:15] != 5'd0);
            d.sys.tval      = f.insn;                            // 万一没有这个 CSR，mtval 要的是指令本身
        end else if (is_mret) begin
            d.sys.mret = 1'b1;
        end else if (ctrl.halt && !EBREAK_HALTS) begin
            d.ctrl      = '0;
            d.sys.exc   = 1'b1;
            d.sys.cause = 4'd3;
        end else if (ctrl.illegal && !is_wfi) begin              // wfi 当作空操作
            d.ctrl      = '0;                                    // 有异常的指令什么都不许做
            d.sys.exc   = 1'b1;
            d.sys.cause = is_ecall ? 4'd11 : 4'd2;
            d.sys.tval  = is_ecall ? 32'd0 : f.insn;
        end
    end

    always_comb begin
        p.valid    = valid;
        p.alone    = d.sys.csr || d.sys.mret || d.ctrl.halt;
        p.mem      = d.ctrl.mem_re || d.ctrl.mem_we;
        p.muldiv   = d.muldiv;
        p.cf       = d.ctrl.branch || d.ctrl.jump;
        p.we       = d.ctrl.reg_we && f.insn[11:7] != 5'd0;
        p.rd       = f.insn[11:7];
        p.uses_rs1 = d.ctrl.uses_rs1;
        p.uses_rs2 = d.ctrl.uses_rs2;
        p.rs1      = f.insn[19:15];
        p.rs2      = f.insn[24:20];
    end
endmodule
