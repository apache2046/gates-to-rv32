// 译码器的另一种写法：先认出是哪一类，再给每个控制信号列一个式子。没有 case，也没有 if。
// 对全部 2^32 种输入，输出都和 common/decoder.sv 相同（make eq-decoder 证明）
module decoder (
    input  logic [31:0]   insn,
    output rv_pkg::ctrl_t ctrl,
    output logic [31:0]   imm
);
    logic [6:0] op, funct7;
    logic [2:0] f3;
    assign op     = insn[6:0];
    assign f3     = insn[14:12];
    assign funct7 = insn[31:25];

    // ── 是哪一类：11 根线，最多一根为 1 ──
    logic is_reg, is_imm, is_load, is_store, is_branch, is_jal, is_jalr, is_lui, is_auipc;
    logic is_fence, is_ebreak;
    assign is_reg    = (op == rv_pkg::OP_REG);
    assign is_imm    = (op == rv_pkg::OP_IMM);
    assign is_load   = (op == rv_pkg::OP_LOAD);
    assign is_store  = (op == rv_pkg::OP_STORE);
    assign is_branch = (op == rv_pkg::OP_BRANCH);
    assign is_jal    = (op == rv_pkg::OP_JAL);
    assign is_jalr   = (op == rv_pkg::OP_JALR);
    assign is_lui    = (op == rv_pkg::OP_LUI);
    assign is_auipc  = (op == rv_pkg::OP_AUIPC);
    assign is_fence  = (op == rv_pkg::OP_FENCE);
    assign is_ebreak = (insn == 32'h0010_0073);

    // ── 每个控制信号：哪几类指令要它 ──
    logic shift, sub_or_sra;
    assign shift      = (f3 == 3'b001) || (f3 == 3'b101);
    assign sub_or_sra = insn[30] && (is_reg || (is_imm && shift));

    assign ctrl.reg_we   = is_reg | is_imm | is_load | is_jal | is_jalr | is_lui | is_auipc;
    assign ctrl.uses_rs1 = is_reg | is_imm | is_load | is_store | is_branch | is_jalr;
    assign ctrl.uses_rs2 = is_reg | is_store | is_branch;
    assign ctrl.a_sel    = (is_branch | is_jal | is_auipc) ? rv_pkg::A_PC :
                           is_lui ? rv_pkg::A_ZERO : rv_pkg::A_RS1;
    assign ctrl.b_sel    = is_reg ? rv_pkg::B_RS2 : rv_pkg::B_IMM;
    assign ctrl.alu_op   = {sub_or_sra, (is_reg | is_imm) ? f3 : 3'b000};
    assign ctrl.wb_sel   = is_load ? rv_pkg::WB_MEM :
                           (is_jal | is_jalr) ? rv_pkg::WB_PC4 : rv_pkg::WB_ALU;
    assign ctrl.mem_re   = is_load;
    assign ctrl.mem_we   = is_store;
    assign ctrl.branch   = is_branch;
    assign ctrl.jump     = is_jal | is_jalr;
    assign ctrl.jalr     = is_jalr;
    assign ctrl.halt     = is_ebreak;

    // ── 合法的只有这些，其余都是非法指令 ──
    logic f7_zero, f7_alt, legal;
    assign f7_zero = (funct7 == 7'b0000000);
    assign f7_alt  = (funct7 == 7'b0100000);
    assign legal   = (is_reg    && (f7_zero || (f7_alt && (f3 == 3'b000 || f3 == 3'b101))))
                  || (is_imm    && (!shift || f7_zero || (f7_alt && f3 == 3'b101)))
                  || (is_load   && f3 != 3'b011 && f3 != 3'b110 && f3 != 3'b111)
                  || (is_store  && f3 <= 3'b010)
                  || (is_branch && f3 != 3'b010 && f3 != 3'b011)
                  || (is_jalr   && f3 == 3'b000)
                  || (is_fence  && f3 == 3'b000)
                  || is_jal || is_lui || is_auipc || is_ebreak;
    assign ctrl.illegal = !legal;

    // ── 立即数：每一位只从少数几个位置来，按位拼 ──
    logic s, i_like;
    assign s          = insn[31];
    assign i_like     = !(is_store | is_branch | is_jal | is_lui | is_auipc);
    assign imm[31]    = s;
    assign imm[30:20] = (is_lui | is_auipc) ? insn[30:20] : {11{s}};
    assign imm[19:12] = (is_lui | is_auipc | is_jal) ? insn[19:12] : {8{s}};
    assign imm[11]    = (is_lui | is_auipc) ? 1'b0 : is_jal ? insn[20] : is_branch ? insn[7] : s;
    assign imm[10:5]  = (is_lui | is_auipc) ? 6'b0 : insn[30:25];
    assign imm[4:1]   = (is_lui | is_auipc) ? 4'b0 : (is_store | is_branch) ? insn[11:8] : insn[24:21];
    assign imm[0]     = i_like ? insn[20] : is_store ? insn[7] : 1'b0;
endmodule
