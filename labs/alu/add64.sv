// 只用 32 位的 ALU 做 64 位加法。ALU 没有进位输出，进位是“比”出来的
//   lo = a_lo + b_lo          和绕回去了，就一定比加数小
//   c  = (lo < a_lo)          所以这个比较的结果就是进位
//   hi = a_hi + b_hi + c
module add64 (
    input  logic [63:0] a,
    input  logic [63:0] b,
    output logic [63:0] y
);
    logic [31:0] lo, c, t;

    alu u_lo  (.a(a[31:0]),  .b(b[31:0]),  .op(alu_pkg::ALU_ADD),  .y(lo));
    alu u_c   (.a(lo),       .b(a[31:0]),  .op(alu_pkg::ALU_SLTU), .y(c));
    alu u_t   (.a(a[63:32]), .b(b[63:32]), .op(alu_pkg::ALU_ADD),  .y(t));
    alu u_hi  (.a(t),        .b(c),        .op(alu_pkg::ALU_ADD),  .y(y[63:32]));
    assign y[31:0] = lo;
endmodule
