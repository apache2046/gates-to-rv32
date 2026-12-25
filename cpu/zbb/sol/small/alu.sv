// 同样的 27 种运算，能合用的都合用：一排取反器、一个加法器、一个移位器。
// 数前导零、末尾零各做各的：要合用就得在前面加一排“要不要颠倒”的选择器，反而更贵。
// 两个数零的电路从“一位一位看过去”换成“对半分”，不省晶体管，省的是级数
module alu (
    input  logic [31:0]      a,
    input  logic [31:0]      b,
    input  alu_pkg::alu_op_t op,
    output logic [31:0]      y
);
    // ── 加、减、比较；andn、orn、xnor 借用同一排取反器 ──
    logic        sub, inv, sgn, less;
    logic [31:0] b_eff, add_y;
    logic [32:0] sum;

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
    assign sgn   = op == alu_pkg::ALU_SLT || op == alu_pkg::ALU_MIN || op == alu_pkg::ALU_MAX;
    assign less  = (sgn && a[31] != b[31]) ? a[31] : ~sum[32];

    // ── 五种移位合用一个漏斗移位器：63 位的长条，上面开一个 32 位的窗口，往高处挪 n 位 ──
    //    srl  {31 个 0, a}     sra  {31 个符号位, a}     ror、rol  {a 的低 31 位, a}     sll  {a, 31 个 0}
    //    左移 s 位，窗口挪 31 - s 位，也就是 ~s；循环左移 s 位等于循环右移 32 - s 位，也就是 ~s + 1
    logic        sll, rol, turn;
    logic [4:0]  n;
    logic [62:0] w0;
    logic [46:0] w1;
    logic [38:0] w2;
    logic [34:0] w3;
    logic [32:0] w4;
    logic [31:0] shift_y;
    assign sll  = op == alu_pkg::ALU_SLL;
    assign rol  = op == alu_pkg::ALU_ROL;
    assign turn = rol || op == alu_pkg::ALU_ROR;
    assign n    = ((sll || rol) ? ~b[4:0] : b[4:0]) + {4'b0, rol};
    assign w0   = sll ? {a, 31'b0} : {turn ? a[30:0] : {31{op == alu_pkg::ALU_SRA && a[31]}}, a};
    assign w1   = n[4] ? w0[62:16] : w0[46:0];
    assign w2   = n[3] ? w1[46: 8] : w1[38:0];
    assign w3   = n[2] ? w2[38: 4] : w2[34:0];
    assign w4   = n[1] ? w3[34: 2] : w3[32:0];
    assign shift_y = n[0] ? w4[32:1] : w4[31:0];

    // ── 数零：每一步问“这一半全是 0 吗”，是就跳过它，答案的这一位记 1。五步看完，比从头看到尾短得多 ──
    logic [4:0]  lz, tz;
    logic [15:0] l16, t16;
    logic [7:0]  l8, t8;
    logic [3:0]  l4, t4;
    logic [1:0]  l2, t2;
    logic        zero;
    assign zero  = (a == 32'd0);                        // 全是 0：五步都跳过，数出 31，单独处理
    assign lz[4] = (a[31:16]  == '0);  assign l16 = lz[4] ? a[15:0]  : a[31:16];      // 从高位看起
    assign lz[3] = (l16[15:8] == '0);  assign l8  = lz[3] ? l16[7:0] : l16[15:8];
    assign lz[2] = (l8[7:4]   == '0);  assign l4  = lz[2] ? l8[3:0]  : l8[7:4];
    assign lz[1] = (l4[3:2]   == '0);  assign l2  = lz[1] ? l4[1:0]  : l4[3:2];
    assign lz[0] = ~l2[1];
    assign tz[4] = (a[15:0]   == '0);  assign t16 = tz[4] ? a[31:16]  : a[15:0];      // 从低位看起
    assign tz[3] = (t16[7:0]  == '0);  assign t8  = tz[3] ? t16[15:8] : t16[7:0];
    assign tz[2] = (t8[3:0]   == '0);  assign t4  = tz[2] ? t8[7:4]   : t8[3:0];
    assign tz[1] = (t4[1:0]   == '0);  assign t2  = tz[1] ? t4[3:2]   : t4[1:0];
    assign tz[0] = ~t2[0];

    // ── 数 1 ──
    logic [5:0] cpop;
    always_comb begin
        cpop = 6'd0;
        for (int i = 0; i < 32; i++) cpop = cpop + 6'(a[i]);
    end

    always_comb begin
        case (op)
            alu_pkg::ALU_SLT, alu_pkg::ALU_SLTU:  y = {31'b0, less};
            alu_pkg::ALU_MIN, alu_pkg::ALU_MINU:  y = less ? a : b;
            alu_pkg::ALU_MAX, alu_pkg::ALU_MAXU:  y = less ? b : a;
            alu_pkg::ALU_XOR, alu_pkg::ALU_XNOR:  y = a ^ b_eff;
            alu_pkg::ALU_OR,  alu_pkg::ALU_ORN:   y = a | b_eff;
            alu_pkg::ALU_AND, alu_pkg::ALU_ANDN:  y = a & b_eff;
            alu_pkg::ALU_SLL, alu_pkg::ALU_SRL, alu_pkg::ALU_SRA,
            alu_pkg::ALU_ROL, alu_pkg::ALU_ROR:   y = shift_y;
            alu_pkg::ALU_CLZ:                     y = {26'b0, zero, zero ? 5'd0 : lz};
            alu_pkg::ALU_CTZ:                     y = {26'b0, zero, zero ? 5'd0 : tz};
            alu_pkg::ALU_CPOP:                    y = {26'b0, cpop};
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
    assign unused = &{1'b0, l2[0], t2[1]};
endmodule
