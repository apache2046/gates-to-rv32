// 写错的版本：直接拿差的符号位当作有符号比较的结果
// （由 alu.sv 改一处得到：assign lt  = (a[31] == b[31]) ? sum[31] : a[31];        // 同号看差的符号；异号时负的那个小  →  assign lt  = sum[31];）
// RV32I 的算术逻辑单元：10 种运算，纯组合逻辑。
// 移位量取 b 的低 5 位。
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    // ── 加、减、两种比较共用一个 33 位加法器：a - b = a + ~b + 1 ──
    logic        sub;
    logic [31:0] b_eff;
    logic [32:0] sum;                   // sum[32] 是最高位的进位输出
    logic [31:0] add_y;

    assign sub   = (op == alu_pkg::ALU_SUB) || (op == alu_pkg::ALU_SLT) || (op == alu_pkg::ALU_SLTU);
    assign b_eff = sub ? ~b : b;
    assign sum   = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign add_y = sum[31:0];

    // ── 比较结果从 a - b 里读出来 ──
    logic lt, ltu;
    assign ltu = ~sum[32];                                  // 没有进位输出 = 有借位 = a < b
    assign lt  = sum[31];

    // ── 移位量只看低 5 位 ──
    logic [4:0] shamt;
    assign shamt = b[4:0];

    // ── 结果选择 ──
    always_comb begin
        case (op)
            alu_pkg::ALU_ADD:  y = add_y;
            alu_pkg::ALU_SUB:  y = add_y;
            alu_pkg::ALU_SLL:  y = a << shamt;
            alu_pkg::ALU_SLT:  y = {31'b0, lt};
            alu_pkg::ALU_SLTU: y = {31'b0, ltu};
            alu_pkg::ALU_XOR:  y = a ^ b;
            alu_pkg::ALU_SRL:  y = a >> shamt;
            alu_pkg::ALU_SRA:  y = $signed(a) >>> shamt;
            alu_pkg::ALU_OR:   y = a | b;
            alu_pkg::ALU_AND:  y = a & b;
            default:           y = add_y;
        endcase
    end
endmodule
