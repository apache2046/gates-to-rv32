// 算术逻辑单元：RV32I 的 10 种运算，加上 Zbb 的 17 种（rori 和 ror 是同一种）。纯组合逻辑。
// 这一份以好懂为先：取反器和比较器跟原来的部分合用，移位和计数各写各的
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    // ── 要减、要比大小，就算 a + ~b + 1；andn、orn、xnor 借用同一排取反器 ──
    logic        sub, inv, sgn;
    logic [31:0] b_eff, add_y;
    logic [32:0] sum;                   // 多留一位：sum[32] 是最高位的进位输出

    always_comb begin
        case (op)
            alu_pkg::ALU_SUB, alu_pkg::ALU_SLT, alu_pkg::ALU_SLTU, alu_pkg::ALU_MIN,
            alu_pkg::ALU_MINU, alu_pkg::ALU_MAX, alu_pkg::ALU_MAXU:  sub = 1'b1;
            default:                                                 sub = 1'b0;
        endcase
    end
    assign inv   = sub || op == alu_pkg::ALU_ANDN || op == alu_pkg::ALU_ORN
                       || op == alu_pkg::ALU_XNOR;
    assign b_eff = inv ? ~b : b;
    assign sum   = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign add_y = sum[31:0];

    // ── 比较：slt、sltu 直接要这一位，min、max 一族拿它去挑一个 ──
    logic less;
    assign sgn  = op == alu_pkg::ALU_SLT || op == alu_pkg::ALU_MIN || op == alu_pkg::ALU_MAX;
    assign less = (sgn && a[31] != b[31]) ? a[31]       // 有符号、两数异号：负的那个小
                                          : ~sum[32];   // 其余：没有进位 = 不够减 = a 小

    // ── 移位。循环移位把两份 a 接在一起，从里面取 32 位 ──
    logic [4:0]  shamt;
    logic [63:0] turn_l, turn_r;
    assign shamt  = b[4:0];
    assign turn_l = {a, a} << shamt;                    // 取高 32 位
    assign turn_r = {a, a} >> shamt;                    // 取低 32 位

    // ── 数个数：三个循环，展开以后各是一套电路 ──
    logic [5:0] clz, ctz, cpop;
    always_comb begin
        clz  = 6'd32;                                   // 全是 0 时的答案
        ctz  = 6'd32;
        cpop = 6'd0;
        for (int i = 0; i < 32; i++) if (a[i])    clz  = 6'(31 - i);      // 最后写下的是最高的 1
        for (int i = 31; i >= 0; i--) if (a[i])   ctz  = 6'(i);           // 最后写下的是最低的 1
        for (int i = 0; i < 32; i++)              cpop = cpop + 6'(a[i]);
    end

    // ── 所有结果同时都在，这里只决定把哪一个送出去 ──
    always_comb begin
        case (op)
            alu_pkg::ALU_ADD, alu_pkg::ALU_SUB:   y = add_y;
            alu_pkg::ALU_SLT, alu_pkg::ALU_SLTU:  y = {31'b0, less};
            alu_pkg::ALU_MIN, alu_pkg::ALU_MINU:  y = less ? a : b;
            alu_pkg::ALU_MAX, alu_pkg::ALU_MAXU:  y = less ? b : a;
            alu_pkg::ALU_XOR, alu_pkg::ALU_XNOR:  y = a ^ b_eff;
            alu_pkg::ALU_OR,  alu_pkg::ALU_ORN:   y = a | b_eff;
            alu_pkg::ALU_AND, alu_pkg::ALU_ANDN:  y = a & b_eff;
            alu_pkg::ALU_SLL:                     y = a << shamt;
            alu_pkg::ALU_SRL:                     y = a >> shamt;
            alu_pkg::ALU_SRA:                     y = $signed(a) >>> shamt;
            alu_pkg::ALU_ROL:                     y = turn_l[63:32];
            alu_pkg::ALU_ROR:                     y = turn_r[31:0];
            alu_pkg::ALU_CLZ:                     y = {26'b0, clz};
            alu_pkg::ALU_CTZ:                     y = {26'b0, ctz};
            alu_pkg::ALU_CPOP:                    y = {27'b0, cpop[4:0]};
            alu_pkg::ALU_SEXTB:                   y = {{24{a[7]}}, a[7:0]};
            alu_pkg::ALU_SEXTH:                   y = {{16{a[15]}}, a[15:0]};
            alu_pkg::ALU_ZEXTH:                   y = {16'b0, a[15:0]};
            alu_pkg::ALU_ORCB:                    y = {{8{|a[31:24]}}, {8{|a[23:16]}},
                                                       {8{|a[15:8]}},  {8{|a[7:0]}}};
            alu_pkg::ALU_REV8:                    y = {a[7:0], a[15:8], a[23:16], a[31:24]};
            default:                              y = add_y;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, turn_l[31:0], turn_r[63:32]};
endmodule
