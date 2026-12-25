// 项目 1：七段显示计算器。纯组合逻辑，没有时钟。
//   a、b   两个 8 位无符号数
//   op     00 加，01 减，10 乘，11 除（只要商）
//   seg    四位数码管，seg[3] 在最左边。每一位是 {g, f, e, d, c, b, a}，1 表示点亮：
//
//             a
//           ┌───┐
//         f │   │ b
//           ├─g─┤
//         e │   │ c
//           └───┘
//             d
//
// 现在只是一个壳：不管输入什么，永远显示 0。
// 在 ex/ 里新建别的 .sv 文件来放你自己的模块，make ex-calc 会把它们一起编译
module calc (
    input  logic [7:0]      a, b,
    input  logic [1:0]      op,
    output logic [3:0][6:0] seg
);
    assign seg[3] = 7'b000_0000;
    assign seg[2] = 7'b000_0000;
    assign seg[1] = 7'b000_0000;
    assign seg[0] = 7'b011_1111;

    logic unused;                       // 用上 a、b、op 以后，把这两行删掉
    assign unused = &{1'b0, a, b, op};
endmodule
