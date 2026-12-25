// 一个加法器又算加又算减：减去 b 等于加上“b 取反再加一”。顺手给出四个标志
module addsub #(
    parameter int W = 32
) (
    input  logic [W-1:0] a,
    input  logic [W-1:0] b,
    input  logic         sub,                   // 1：a - b
    output logic [W-1:0] y,
    output logic         zero,
    output logic         neg,
    output logic         carry,                 // 减法时 1 表示够减（没有借位）
    output logic         ovf                    // 有符号溢出：两个同号的数加出了相反的符号
);
    logic [W-1:0] bx;
    assign bx = b ^ {W{sub}};                   // sub 复制成 W 位再异或：减法时按位取反

    assign {carry, y} = {1'b0, a} + {1'b0, bx} + (W+1)'(sub);

    assign zero = (y == '0);
    assign neg  = y[W-1];
    assign ovf  = (a[W-1] == bx[W-1]) && (y[W-1] != a[W-1]);
endmodule
