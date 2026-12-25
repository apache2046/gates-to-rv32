// 参考答案：有符号 Q8.8 乘法，四舍五入，装不下就夹在两头
module qmul (
    input  logic signed [15:0] a, b,
    output logic signed [15:0] y
);
    logic signed [31:0] full, near;

    assign full = a * b;
    assign near = (full + 32'sd128) >>> 8;              // 加半格再右移：四舍五入，小数回到 8 位

    always_comb begin
        if (near > 32'sd32767)       y = 16'sh7FFF;     // 比最大的正数还大
        else if (near < -32'sd32768) y = 16'sh8000;     // 比最小的负数还小
        else                         y = near[15:0];
    end
endmodule
