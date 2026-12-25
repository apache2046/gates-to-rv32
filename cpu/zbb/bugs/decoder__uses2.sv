// 译码器：把 32 位指令翻译成控制信号和立即数。纯组合逻辑，认得 RV32I 和 Zbb
module decoder (
    input  logic [31:0]   insn,
    output rv_pkg::ctrl_t ctrl,
    output logic [31:0]   imm
);
    // ── 把指令里固定位置的几段取出来 ──
    logic [6:0] opcode, funct7;
    logic [2:0] funct3;
    logic [4:0] field2;                                // 平时是 rs2 的编号；只有一个源的指令拿它当编码用
    assign opcode = insn[6:0];
    assign funct3 = insn[14:12];
    assign funct7 = insn[31:25];
    assign field2 = insn[24:20];

    // ── 五种立即数：都从第 31 位做符号扩展 ──
    logic [31:0] imm_i, imm_s, imm_b, imm_u, imm_j;
    assign imm_i = {{20{insn[31]}}, insn[31:20]};
    assign imm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
    assign imm_b = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0};
    assign imm_u = {insn[31:12], 12'b0};
    assign imm_j = {{11{insn[31]}}, insn[31], insn[19:12], insn[20], insn[30:21], 1'b0};

    always_comb begin
        // 默认值：一条什么也不改的指令。每个分支只写和默认值不同的地方
        ctrl.reg_we   = 1'b0;
        ctrl.uses_rs1 = 1'b0;
        ctrl.uses_rs2 = 1'b0;
        ctrl.a_sel    = rv_pkg::A_RS1;
        ctrl.b_sel    = rv_pkg::B_IMM;
        ctrl.alu_op   = alu_pkg::ALU_ADD;
        ctrl.wb_sel   = rv_pkg::WB_ALU;
        ctrl.mem_re   = 1'b0;
        ctrl.mem_we   = 1'b0;
        ctrl.branch   = 1'b0;
        ctrl.jump     = 1'b0;
        ctrl.jalr     = 1'b0;
        ctrl.halt     = 1'b0;
        ctrl.illegal  = 1'b0;
        imm           = imm_i;

        case (opcode)
            rv_pkg::OP_REG: begin                      // rd = rs1 运算 rs2
                ctrl.reg_we   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                ctrl.b_sel    = rv_pkg::B_RS2;
                case (funct7)
                    7'b0000000: ctrl.alu_op = {2'b00, funct3};         // 十种里的八种
                    7'b0100000: begin                                  // sub sra，以及 xnor orn andn
                        ctrl.alu_op  = {2'b01, funct3};
                        ctrl.illegal = (funct3 == 3'b001 || funct3 == 3'b010 || funct3 == 3'b011);
                    end
                    7'b0000101: begin
                        case (funct3)
                            3'b100:  ctrl.alu_op  = alu_pkg::ALU_MIN;
                            3'b101:  ctrl.alu_op  = alu_pkg::ALU_MINU;
                            3'b110:  ctrl.alu_op  = alu_pkg::ALU_MAX;
                            3'b111:  ctrl.alu_op  = alu_pkg::ALU_MAXU;
                            default: ctrl.illegal = 1'b1;
                        endcase
                    end
                    7'b0110000: begin
                        ctrl.uses_rs2 = 1'b0;
                        case (funct3)
                            3'b001:  ctrl.alu_op  = alu_pkg::ALU_ROL;
                            3'b101:  ctrl.alu_op  = alu_pkg::ALU_ROR;
                            default: ctrl.illegal = 1'b1;
                        endcase
                    end
                    7'b0000100: begin                                  // zext.h：rs2 那一格必须是 0
                        ctrl.alu_op   = alu_pkg::ALU_ZEXTH;
                        ctrl.uses_rs2 = 1'b0;
                        ctrl.illegal  = !(funct3 == 3'b100 && field2 == 5'd0);
                    end
                    default: ctrl.illegal = 1'b1;
                endcase
            end
            rv_pkg::OP_IMM: begin                      // rd = rs1 运算 常数，以及只有一个源的指令
                ctrl.reg_we   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.alu_op   = {2'b00, funct3};       // 第 30 位是立即数的一位，不能看；下面两类除外
                if (funct3 == 3'b001) begin
                    if (funct7 == 7'b0110000) begin                    // 只有一个源：靠 rs2 那一格区分
                        case (field2)
                            5'd0:    ctrl.alu_op  = alu_pkg::ALU_CLZ;
                            5'd1:    ctrl.alu_op  = alu_pkg::ALU_CTZ;
                            5'd2:    ctrl.alu_op  = alu_pkg::ALU_CPOP;
                            5'd4:    ctrl.alu_op  = alu_pkg::ALU_SEXTB;
                            5'd5:    ctrl.alu_op  = alu_pkg::ALU_SEXTH;
                            default: ctrl.illegal = 1'b1;
                        endcase
                    end else begin
                        ctrl.illegal = (funct7 != 7'b0000000);         // slli
                    end
                end else if (funct3 == 3'b101) begin
                    case (funct7)
                        7'b0000000: ctrl.alu_op = alu_pkg::ALU_SRL;    // srli
                        7'b0100000: ctrl.alu_op = alu_pkg::ALU_SRA;    // srai
                        7'b0110000: ctrl.alu_op = alu_pkg::ALU_ROR;    // rori：移位量在立即数的低 5 位
                        7'b0010100: begin ctrl.alu_op = alu_pkg::ALU_ORCB; ctrl.illegal = (field2 != 5'd7);  end
                        7'b0110100: begin ctrl.alu_op = alu_pkg::ALU_REV8; ctrl.illegal = (field2 != 5'd24); end
                        default:    ctrl.illegal = 1'b1;
                    endcase
                end
            end
            rv_pkg::OP_LOAD: begin                     // lb lh lw lbu lhu：地址 = rs1 + imm
                ctrl.reg_we   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.mem_re   = 1'b1;
                ctrl.wb_sel   = rv_pkg::WB_MEM;
                if (funct3 == 3'b011 || funct3 == 3'b110 || funct3 == 3'b111) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_STORE: begin                    // sb sh sw：地址 = rs1 + imm
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                ctrl.mem_we   = 1'b1;
                imm           = imm_s;
                if (funct3 > 3'b010) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_BRANCH: begin                   // beq bne blt bge bltu bgeu：目标 = pc + imm
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                ctrl.branch   = 1'b1;
                ctrl.a_sel    = rv_pkg::A_PC;
                imm           = imm_b;
                if (funct3 == 3'b010 || funct3 == 3'b011) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_JAL: begin                      // 目标 = pc + imm，rd = pc + 4
                ctrl.reg_we   = 1'b1;
                ctrl.jump     = 1'b1;
                ctrl.a_sel    = rv_pkg::A_PC;
                ctrl.wb_sel   = rv_pkg::WB_PC4;
                imm           = imm_j;
            end
            rv_pkg::OP_JALR: begin                     // 目标 = rs1 + imm，rd = pc + 4
                ctrl.reg_we   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.jump     = 1'b1;
                ctrl.jalr     = 1'b1;
                ctrl.wb_sel   = rv_pkg::WB_PC4;
                if (funct3 != 3'b000) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_LUI: begin                      // rd = 0 + imm
                ctrl.reg_we   = 1'b1;
                ctrl.a_sel    = rv_pkg::A_ZERO;
                imm           = imm_u;
            end
            rv_pkg::OP_AUIPC: begin                    // rd = pc + imm
                ctrl.reg_we   = 1'b1;
                ctrl.a_sel    = rv_pkg::A_PC;
                imm           = imm_u;
            end
            rv_pkg::OP_FENCE: begin                    // 只有一个核、没有 cache：当作空操作
                if (funct3 != 3'b000) ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_SYSTEM: begin
                if (insn == 32'h0010_0073) ctrl.halt = 1'b1;       // ebreak：本篇约定用它停机
                else                       ctrl.illegal = 1'b1;    // ecall 和 CSR 指令要等有了 trap
            end
            default: ctrl.illegal = 1'b1;
        endcase
    end
endmodule
