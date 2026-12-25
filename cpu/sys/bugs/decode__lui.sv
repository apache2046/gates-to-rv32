// 译码器：32 位指令 → 控制信号和立即数。纯组合逻辑。
// 不认识的指令只报 illegal，别的信号都保持“什么也不做”，后面的级就不会误动。
// 和特权级有关的判断（U 态不许 mret、CSR 存不存在……）不在这里：特权级要到 M 段才算数。
module decode #(
    parameter bit M_EXT  = 1'b1,
    parameter bit A_EXT  = 1'b1,
    parameter bit CUSTOM = 1'b0
) (
    input  logic [31:0]    insn,
    output sys_pkg::ctrl_t ctrl,
    output logic [31:0]    imm,
    output logic           illegal
);
    logic [2:0] funct3;
    logic [6:0] funct7;
    logic [4:0] funct5;
    assign funct3 = insn[14:12];
    assign funct7 = insn[31:25];
    assign funct5 = insn[31:27];                 // 原子操作的种类

    // ── 五种立即数：都从第 31 位做符号扩展 ──
    logic [31:0] imm_i, imm_s, imm_b, imm_u, imm_j;
    assign imm_i = {{20{insn[31]}}, insn[31:20]};
    assign imm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
    assign imm_b = {{20{insn[31]}}, insn[7], insn[30:25], insn[11:8], 1'b0};
    assign imm_u = {insn[31:12], 12'b0};
    assign imm_j = {{12{insn[31]}}, insn[19:12], insn[20], insn[30:21], 1'b0};

    logic writes;                                // 这类指令有目的寄存器

    always_comb begin
        ctrl         = '0;
        ctrl.alu_op  = sys_pkg::ALU_ADD;
        ctrl.b_imm   = 1'b1;
        ctrl.funct3  = funct3;
        writes       = 1'b0;
        illegal      = 1'b0;
        imm          = imm_i;

        case (insn[6:0])
            sys_pkg::OP_LUI: begin                                  // rd = 立即数
                writes      = 1'b1;
                ctrl.alu_op = sys_pkg::ALU_ADD;
                imm         = imm_u;
            end
            sys_pkg::OP_AUIPC: begin                                // pc + 立即数，用地址加法器
                writes     = 1'b1;
                ctrl.auipc = 1'b1;
                imm        = imm_u;
            end
            sys_pkg::OP_JAL: begin
                writes   = 1'b1;
                ctrl.jal = 1'b1;
                imm      = imm_j;
            end
            sys_pkg::OP_JALR: begin
                writes        = 1'b1;
                ctrl.jalr     = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                illegal       = (funct3 != 3'b000);
            end
            sys_pkg::OP_BRANCH: begin                               // ALU 做减法，从里面读出大小
                ctrl.branch   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                ctrl.alu_op   = sys_pkg::ALU_SUB;
                ctrl.b_imm    = 1'b0;
                imm           = imm_b;
                illegal       = (funct3[2:1] == 2'b01);
            end
            sys_pkg::OP_LOAD: begin
                writes        = 1'b1;
                ctrl.load     = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                illegal       = (funct3 == 3'b011) || (funct3[2:1] == 2'b11);
            end
            sys_pkg::OP_STORE: begin
                ctrl.store    = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                imm           = imm_s;
                illegal       = (funct3 > 3'b010);
            end
            sys_pkg::OP_IMM: begin
                writes        = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.alu_op   = {1'b0, funct3};
                if (funct3[1:0] == 2'b01) begin                     // 移位：高 7 位区分逻辑和算术
                    ctrl.alu_op = {funct7[5], funct3};
                    illegal     = (funct7 != 7'b0000000)
                                  && !(funct7 == 7'b0100000 && funct3 == 3'b101);
                end
            end
            sys_pkg::OP_REG: begin
                writes        = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                ctrl.b_imm    = 1'b0;
                ctrl.alu_op   = {funct7[5], funct3};
                if (funct7 == 7'b0000001 && M_EXT) ctrl.muldiv = 1'b1;
                else illegal = (funct7 != 7'b0000000)
                               && !(funct7 == 7'b0100000 && (funct3 == 3'b000 || funct3 == 3'b101));
            end
            sys_pkg::OP_FENCE: begin                                // fence 不用做事：访存本就有序
                illegal = (funct3[2:1] != 2'b00);
                if (funct3 == 3'b001) ctrl.sys = sys_pkg::SYS_FENCE_I;
            end
            sys_pkg::OP_AMO: begin                                  // 地址就是 rs1
                writes        = 1'b1;
                ctrl.atomic   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = (funct5 != 5'b00010);               // 只有 lr 不读 rs2
                imm           = 32'd0;
                case (funct5)
                    5'b00010: illegal = (insn[24:20] != 5'd0);      // lr
                    5'b00011, 5'b00001, 5'b00000,                   // sc、swap、add
                    5'b00100, 5'b01100, 5'b01000,                   // xor、and、or
                    5'b10000, 5'b10100, 5'b11000, 5'b11100:         // min、max、minu、maxu
                              illegal = 1'b0;
                    default:  illegal = 1'b1;
                endcase
                if (!A_EXT || funct3 != 3'b010) illegal = 1'b1;
            end
            sys_pkg::OP_CUSTOM: begin                       // 认不认识，由 custom_unit 说了算
                writes        = 1'b1;
                ctrl.custom   = 1'b1;
                ctrl.uses_rs1 = 1'b1;
                ctrl.uses_rs2 = 1'b1;
                illegal       = !CUSTOM;
            end
            sys_pkg::OP_SYSTEM: begin
                if (funct3[1:0] != 2'b00) begin                     // CSR 指令：要写的数从 ALU 来，
                    writes        = 1'b1;
                    ctrl.csr      = 1'b1;
                    ctrl.uses_rs1 = !funct3[2];
                    ctrl.alu_op   = funct3[2] ? sys_pkg::ALU_B : sys_pkg::ALU_ADD;
                                                                    // 是立即数，或者 rs1 + 0
                    imm           = funct3[2] ? {27'b0, insn[19:15]} : 32'd0;
                end else begin
                    case (insn)
                        32'h0000_0073: ctrl.sys = sys_pkg::SYS_ECALL;
                        32'h0010_0073: ctrl.sys = sys_pkg::SYS_EBREAK;
                        32'h3020_0073: ctrl.sys = sys_pkg::SYS_MRET;
                        32'h1050_0073: ctrl.sys = sys_pkg::SYS_WFI;
                        default:       illegal  = 1'b1;
                    endcase
                end
            end
            default: illegal = 1'b1;
        endcase

        ctrl.reg_we = writes && (insn[11:7] != 5'd0);
        if (illegal) begin
            ctrl       = '0;
            ctrl.b_imm = 1'b1;
        end
    end
endmodule
