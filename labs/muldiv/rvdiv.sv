// RISC-V 的四条除法指令：取绝对值，用无符号除法器算，再把正负号补上
module rvdiv (
    input  logic [31:0] a, b,
    input  logic [1:0]  op,         // 00 div，01 divu，10 rem，11 remu：和指令里的编号一致
    output logic [31:0] y
);
    logic        a_neg, b_neg;
    logic [31:0] ua, ub, uq, ur, q, r;

    assign a_neg = ~op[0] & a[31];
    assign b_neg = ~op[0] & b[31];
    assign ua    = a_neg ? -a : a;
    assign ub    = b_neg ? -b : b;

    div_restoring #(.N(32)) u_div (.a(ua), .b(ub), .q(uq), .r(ur));

    assign q = (a_neg != b_neg && b != 32'd0) ? -uq : uq;   // 异号得负；除以 0 时商就是全 1，别动它
    assign r = a_neg ? -ur : ur;                            // 余数跟着被除数的符号
    assign y = op[1] ? r : q;
endmodule
