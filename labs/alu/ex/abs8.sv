// 练习 abs8：8 位有符号数的绝对值
//   y   = |a|
//   ovf = 1 表示绝对值太大，8 位有符号数装不下
module abs8 (
    input  logic [7:0] a,
    output logic [7:0] y,
    output logic       ovf
);
    assign y   = a;         // 只对非负数正确，改好它
    assign ovf = 1'b0;      // 想一想：哪一个输入要让它等于 1
endmodule
