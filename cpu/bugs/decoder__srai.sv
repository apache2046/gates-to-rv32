// 错误 3：srai 被当成了 srli（丢了 funct7 的那一位）
// （由 decoder.sv 改一处得到：if (funct3 == 3'b001 || funct3 == 3'b101) begin // 移位：funct7 区分逻辑 / 算术 ctrl.alu_op = {funct7[5], funct3};  →  if (funct3 == 3'b001 || funct3 == 3'b101) begin // 移位：funct7 区分逻辑 / 算术 ctrl.alu_op = {1'b0, funct3};）
// 译码器：把 32 位指令翻译成控制信号和立即数。纯组合逻辑。
module decoder (
    input  logic [31:0]   insn,
    output rv_pkg::ctrl_t ctrl,
    output logic [31:0]   imm
);
    logic [6:0] opcode;
    logic [2:0] funct3;
    logic [6:0] funct7;

    assign opcode = insn[6:0];
    assign funct3 = insn[14:12];
    assign funct7 = insn[31:25];

    // ── 五种立即数：都从第 31 位做符号扩展 ──
    logic [31:0] imm_i, imm_s, imm_b, imm_u, imm_j;
    assign imm_i = {{20{insn[31]}}, insn[31:20]};
    assign imm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
    assign imm_b = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0};
    assign imm_u = {insn[31:12], 12'b0};
    assign imm_j = {{11{insn[31]}}, insn[31], insn[19:12], insn[20], insn[30:21], 1'b0};

    always_comb begin
        // 默认值：一条什么也不改的指令。每个分支只写和默认值不同的地方
        ctrl.reg_we  = 1'b0;
        ctrl.a_sel   = rv_pkg::A_RS1;
        ctrl.b_sel   = rv_pkg::B_IMM;
        ctrl.alu_op  = alu_pkg::ALU_ADD;
        ctrl.wb_sel  = rv_pkg::WB_ALU;
        ctrl.mem_re  = 1'b0;
        ctrl.mem_we  = 1'b0;
        ctrl.branch  = 1'b0;
        ctrl.jump    = 1'b0;
        ctrl.jalr    = 1'b0;
        ctrl.halt    = 1'b0;
        ctrl.illegal = 1'b0;
        imm          = imm_i;

        case (opcode)
            rv_pkg::OP_REG: begin                          // add sub sll slt sltu xor srl sra or and
                ctrl.reg_we = 1'b1;
                ctrl.b_sel  = rv_pkg::B_RS2;
                ctrl.alu_op = {funct7[5], funct3};
                // funct7 只能是 0；sub 和 sra 是 0100000
                if (funct7 != 7'b0000000 && !(funct7 == 7'b0100000 && (funct3 == 3'b000 || funct3 == 3'b101)))
                    ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_IMM: begin                          // addi slti sltiu xori ori andi slli srli srai
                ctrl.reg_we = 1'b1;
                if (funct3 == 3'b001 || funct3 == 3'b101) begin        // 移位：funct7 区分逻辑 / 算术
                    ctrl.alu_op = {1'b0, funct3};
                    if (funct7 != 7'b0000000 && !(funct7 == 7'b0100000 && funct3 == 3'b101))
                        ctrl.illegal = 1'b1;
                end else begin
                    ctrl.alu_op = {1'b0, funct3};
                end
            end
            rv_pkg::OP_LOAD: begin                         // lb lh lw lbu lhu：地址 = rs1 + imm
                ctrl.reg_we = 1'b1;
                ctrl.mem_re = 1'b1;
                ctrl.wb_sel = rv_pkg::WB_MEM;
                if (funct3 == 3'b011 || funct3 == 3'b110 || funct3 == 3'b111) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_STORE: begin                        // sb sh sw：地址 = rs1 + imm
                ctrl.mem_we = 1'b1;
                imm         = imm_s;
                if (funct3 > 3'b010) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_BRANCH: begin                       // beq bne blt bge bltu bgeu：目标 = PC + imm
                ctrl.branch = 1'b1;
                ctrl.a_sel  = rv_pkg::A_PC;
                imm         = imm_b;
                if (funct3 == 3'b010 || funct3 == 3'b011) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_JAL: begin                          // 目标 = PC + imm，rd = PC + 4
                ctrl.reg_we = 1'b1;
                ctrl.jump   = 1'b1;
                ctrl.a_sel  = rv_pkg::A_PC;
                ctrl.wb_sel = rv_pkg::WB_PC4;
                imm         = imm_j;
            end
            rv_pkg::OP_JALR: begin                         // 目标 = rs1 + imm，rd = PC + 4
                ctrl.reg_we = 1'b1;
                ctrl.jump   = 1'b1;
                ctrl.jalr   = 1'b1;
                ctrl.wb_sel = rv_pkg::WB_PC4;
                if (funct3 != 3'b000) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_LUI: begin                          // rd = 0 + imm
                ctrl.reg_we = 1'b1;
                ctrl.a_sel  = rv_pkg::A_ZERO;
                imm         = imm_u;
            end
            rv_pkg::OP_AUIPC: begin                        // rd = PC + imm
                ctrl.reg_we = 1'b1;
                ctrl.a_sel  = rv_pkg::A_PC;
                imm         = imm_u;
            end
            rv_pkg::OP_FENCE: begin                        // 单核、无缓存：当作空操作
                if (funct3 != 3'b000) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_SYSTEM: begin
                if (insn == 32'h0010_0073) ctrl.halt = 1'b1;           // ebreak
                else                       ctrl.illegal = 1'b1;        // ecall 和 CSR 指令留到第 14 章
            end
            default: ctrl.illegal = 1'b1;
        endcase
    end
endmodule
