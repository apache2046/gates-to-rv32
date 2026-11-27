// 8 位加减法器：一个加法器兼做两件事，并给出四个标志位
//   sub = 0：y = a + b        sub = 1：y = a - b = a + ~b + 1
module addsub (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic       sub,
    output logic [7:0] y,
    output logic       carry,     // 最高位的进位输出
    output logic       overflow,  // 有符号溢出
    output logic       zero,      // 结果为 0
    output logic       negative   // 结果的符号位
);
    logic [7:0] b_eff;
    assign b_eff = sub ? ~b : b;                           // 减法时把 b 按位取反
    assign {carry, y} = {1'b0, a} + {1'b0, b_eff} + {8'b0, sub};   // sub 同时充当“+1”

    // 有符号溢出：两个加数同号，和的符号却和它们相反
    assign overflow = (a[7] == b_eff[7]) && (y[7] != a[7]);
    assign zero     = (y == 8'd0);
    assign negative = y[7];
endmodule
