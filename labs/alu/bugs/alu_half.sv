// RV32I 的算术逻辑单元：10 种运算，纯组合逻辑。后面每一颗处理器用的都是这一份
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    // ── 加、减、两种比较共用一个加法器：a - b = a + ~b + 1 ──
    logic        sub;
    logic [31:0] b_eff, add_y;
    logic [32:0] sum;                   // 多留一位：sum[32] 是最高位的进位输出

    assign sub   = (op == alu_pkg::ALU_SUB) || (op == alu_pkg::ALU_SLT)
                                            || (op == alu_pkg::ALU_SLTU);
    assign b_eff = sub ? ~b : b;
    // 拆成两个 16 位的加法器，进位链短一半，跑得更快
    logic [16:0] lo, hi;
    assign lo    = {1'b0, a[15:0]}  + {1'b0, b_eff[15:0]} + {16'b0, sub};
    assign hi    = {1'b0, a[31:16]} + {1'b0, b_eff[31:16]};
    assign sum   = {hi, lo[15:0]};
    assign add_y = sum[31:0];

    // ── 两个比较结果从 a - b 里读出来，不再另做减法 ──
    logic lt, ltu;
    assign ltu = ~sum[32];                              // 没有进位 = 不够减 = a < b（无符号）
    assign lt  = (a[31] == b[31]) ? sum[31] : a[31];    // 同号看差的符号；异号时负的那个小

    // ── 移位量只看 b 的低 5 位，这是 RISC-V 的规定 ──
    logic [4:0] shamt;
    assign shamt = b[4:0];

    // ── 所有结果同时都在，这里只决定把哪一个送出去 ──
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
