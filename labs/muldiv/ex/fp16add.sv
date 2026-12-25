// 练习：半精度浮点加法，两个数同号。
//   输入是规格化数或 0，不会是无穷大和 NaN
//   向最近的数舍入，正好一半时取偶数；太大给无穷大
// 步骤：
//   ① 分出大小（同号时，去掉符号位直接当整数比就行）
//   ② 对阶：小的那个尾数右移，移的位数是阶码之差
//   ③ 尾数相加，可能多出一位；规格化
//   ④ 舍入（做法和 fp16mul.sv 一样），注意舍入也可能进位
module fp16add (
    input  logic [15:0] a, b,
    output logic [15:0] y
);
    logic [15:0] hi, lo;
    assign {hi, lo} = (a[14:0] >= b[14:0]) ? {a, b} : {b, a};

    // 只做了第 ① 步：直接把大的那个送出去
    assign y = hi;

    logic unused;
    assign unused = &{1'b0, lo};
endmodule
