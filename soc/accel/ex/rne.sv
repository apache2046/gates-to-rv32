// 练习 rne：acc ÷ 2^shift，舍入到最近的整数；正好在两个整数中间时，取偶数的那个（round half to even）。
// acc 有符号，shift 是 1 – 31。shift = 2 时的例子：
//     acc     5     6     7    10    14    −5    −6    −10    −14
//     商    1.25  1.5  1.75   2.5   3.5  −1.25  −1.5  −2.5   −3.5
//     out     1     2     2     2     4    −1    −2     −2     −4
module rne (
    input  logic [31:0] acc,
    input  logic [4:0]  shift,
    output logic [31:0] out
);
    // 现在是向下取整
    assign out = 32'($signed(acc) >>> shift);
endmodule
