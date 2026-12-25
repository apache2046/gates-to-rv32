// 练习：8 位加减法器，只许用一个加法器
//   sub = 0：y = a + b
//   sub = 1：y = a - b
//   carry     最高位送出来的进位。减法时，1 表示够减（a >= b，按无符号数）
//   overflow  按有符号数看，真正的结果超出了 -128 到 127
//   zero      y 等于 0
//   negative  y 的符号位
module addsub (
    input  logic [7:0] a, b,
    input  logic       sub,
    output logic [7:0] y,
    output logic       carry, overflow, zero, negative
);
    logic [7:0] b_eff;                      // 真正送进加法器的第二个数
    assign b_eff = b;                       // 减法时应当是什么？

    assign {carry, y} = {1'b0, a} + {1'b0, b_eff};      // 还少一个加数
    assign overflow   = 1'b0;               // 补上
    assign zero       = 1'b0;               // 补上
    assign negative   = 1'b0;               // 补上
endmodule
