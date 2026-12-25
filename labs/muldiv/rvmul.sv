// RISC-V 的四条乘法指令，共用一个 33 × 33 位的有符号乘法器
module rvmul (
    input  logic [31:0] a, b,
    input  logic [1:0]  op,         // 00 mul，01 mulh，10 mulhsu，11 mulhu：和指令里的编号一致
    output logic [31:0] y
);
    logic               a_signed, b_signed;
    logic signed [32:0] xa, xb;     // 多一位：无符号数补 0，有符号数补符号位，都成了有符号数
    logic signed [63:0] p;

    assign a_signed = (op == 2'b01) || (op == 2'b10);
    assign b_signed = (op == 2'b01);
    assign xa = {a_signed & a[31], a};
    assign xb = {b_signed & b[31], b};
    assign p  = xa * xb;
    assign y  = (op == 2'b00) ? p[31:0] : p[63:32];
endmodule
