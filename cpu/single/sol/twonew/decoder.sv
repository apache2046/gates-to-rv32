// 练习 twonew 的参考答案
module decoder (
    input  logic [31:0]   insn,
    output rv_pkg::ctrl_t ctrl,
    output logic [31:0]   imm
);
    // ── 把指令里固定位置的几段取出来 ──
    logic [6:0] opcode, funct7;
    logic [2:0] funct3;
    logic       alt;                                   // 第 30 位：add / sub、srl / sra 全靠它区分
    assign opcode = insn[6:0];
    assign funct3 = insn[14:12];
    assign funct7 = insn[31:25];
    assign alt    = insn[30];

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
            rv_pkg::OP_REG: begin                      // add sub sll slt sltu xor srl sra or and
                ctrl.reg_we   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                ctrl.b_sel    = rv_pkg::B_RS2;
                ctrl.alu_op   = {alt, funct3};
                // funct7 只能是 0；sub 和 sra 是 0100000
                if (funct7 != 7'b0000000
                    && !(funct7 == 7'b0100000 && (funct3 == 3'b000 || funct3 == 3'b101)))
                    ctrl.illegal = 1'b1;
            end
            rv_pkg::OP_IMM: begin                      // addi slti sltiu xori ori andi slli srli srai
                ctrl.reg_we   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                if (funct3 == 3'b001 || funct3 == 3'b101) begin    // 移位：funct7 区分逻辑 / 算术
                    ctrl.alu_op = {alt, funct3};
                    if (funct7 != 7'b0000000 && !(funct7 == 7'b0100000 && funct3 == 3'b101))
                        ctrl.illegal = 1'b1;
                end else begin                                     // 其余：第 30 位是立即数的一位，不能看
                    ctrl.alu_op = {1'b0, funct3};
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
            // 自己的两条指令，opcode 是 0001011（手册留给用户自定义的一格），funct7 都是 0：
            //   funct3 = 010  lwx   rd, rs1, rs2     rd = 地址 rs1 + rs2 处的字
            //   funct3 = 000  addpc rd, rs2          rd = pc + rs2
            7'b0001011: begin
                ctrl.reg_we   = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                ctrl.b_sel    = rv_pkg::B_RS2;
                if (funct3 == 3'b010) begin                // lwx：地址的第二个加数换成 rs2，其余和 lw 一样
                    ctrl.uses_rs1 = 1'b1;
                    ctrl.mem_re   = 1'b1;
                    ctrl.wb_sel   = rv_pkg::WB_MEM;
                end else begin                             // addpc：a 输入选 pc，其余和 add 一样
                    ctrl.a_sel    = rv_pkg::A_PC;
                end
                if (funct7 != 7'b0000000 || (funct3 != 3'b010 && funct3 != 3'b000)) ctrl.illegal = 1'b1;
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
