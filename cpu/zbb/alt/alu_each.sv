// 一条指令写一个表达式，什么也不合用：最直接的写法，也是最大的。
// 只用来比较面积和级数（make ways）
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
    assign sum   = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign add_y = sum[31:0];

    // ── 两个比较结果从 a - b 里读出来，不再另做减法 ──
    logic lt, ltu;
    assign ltu = ~sum[32];                              // 没有进位 = 不够减 = a < b（无符号）
    assign lt  = (a[31] == b[31]) ? sum[31] : a[31];    // 同号看差的符号；异号时负的那个小

    // ── 移位量只看 b 的低 5 位，这是 RISC-V 的规定 ──
    logic [4:0] shamt;
    assign shamt = b[4:0];

    logic [5:0] clz, ctz, cpop;
    always_comb begin
        clz = 6'd32; ctz = 6'd32; cpop = 6'd0;
        for (int i = 0; i < 32; i++) if (a[i]) clz = 6'(31 - i);
        for (int i = 31; i >= 0; i--) if (a[i]) ctz = 6'(i);
        for (int i = 0; i < 32; i++) cpop = cpop + 6'(a[i]);
    end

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
            alu_pkg::ALU_ANDN: y = a & ~b;
            alu_pkg::ALU_ORN:  y = a | ~b;
            alu_pkg::ALU_XNOR: y = ~(a ^ b);
            alu_pkg::ALU_MIN:  y = ($signed(a) < $signed(b)) ? a : b;
            alu_pkg::ALU_MAX:  y = ($signed(a) > $signed(b)) ? a : b;
            alu_pkg::ALU_MINU: y = (a < b) ? a : b;
            alu_pkg::ALU_MAXU: y = (a > b) ? a : b;
            alu_pkg::ALU_ROL:  y = (a << shamt) | (a >> (6'd32 - {1'b0, shamt}));
            alu_pkg::ALU_ROR:  y = (a >> shamt) | (a << (6'd32 - {1'b0, shamt}));
            alu_pkg::ALU_CLZ:  y = {26'b0, clz};
            alu_pkg::ALU_CTZ:  y = {26'b0, ctz};
            alu_pkg::ALU_CPOP: y = {26'b0, cpop};
            alu_pkg::ALU_SEXTB: y = {{24{a[7]}}, a[7:0]};
            alu_pkg::ALU_SEXTH: y = {{16{a[15]}}, a[15:0]};
            alu_pkg::ALU_ZEXTH: y = {16'b0, a[15:0]};
            alu_pkg::ALU_ORCB: y = {{8{|a[31:24]}}, {8{|a[23:16]}}, {8{|a[15:8]}}, {8{|a[7:0]}}};
            alu_pkg::ALU_REV8: y = {a[7:0], a[15:8], a[23:16], a[31:24]};
            default:           y = add_y;
        endcase
    end
endmodule
