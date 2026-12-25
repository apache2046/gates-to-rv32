// 参考答案：有符号数除以 4，朝 0 取整。负数先加 3，再算术右移
module sdiv4 (
    input  logic signed [15:0] a,
    output logic signed [15:0] y
);
    logic signed [15:0] fixed;
    assign fixed = a[15] ? a + 16'sd3 : a;
    assign y     = fixed >>> 2;
endmodule
