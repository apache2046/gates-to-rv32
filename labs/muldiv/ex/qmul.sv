// 练习：有符号 Q8.8 乘法。正文的 fixmul.sv 只管无符号数，截断，溢出也不管。这里要求：
//   ① a、b、y 都是有符号的 Q8.8
//   ② 四舍五入到最近的一格（正好一半时，往大的方向）
//   ③ 装不下就饱和：太大给 7fff，太小给 8000
module qmul (
    input  logic signed [15:0] a, b,
    output logic signed [15:0] y
);
    logic signed [31:0] full;

    assign full = a * b;
    assign y    = full[23:8];       // 只做了截断
endmodule
