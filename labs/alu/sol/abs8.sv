// 8 位有符号数的绝对值
module abs8 (
    input  logic [7:0] a,
    output logic [7:0] y,
    output logic       ovf
);
    assign y   = a[7] ? (~a + 8'd1) : a;    // 负数取负：按位取反再加一
    assign ovf = (a == 8'h80);              // -128 取负是 128，8 位有符号数最大只到 127
endmodule
