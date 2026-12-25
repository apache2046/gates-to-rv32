// 练习：有符号数除以 4，朝 0 取整，和 C 语言的 a / 4、RISC-V 的 div 一样。
// 不许用除号，也不要例化除法器
module sdiv4 (
    input  logic signed [15:0] a,
    output logic signed [15:0] y
);
    assign y = a >>> 2;             // 不对：负数是向下取整的
endmodule
