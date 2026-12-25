// 定点数乘法，格式 Q8.8：16 位里高 8 位是整数部分，低 8 位是小数部分。
// 这 16 位当整数读是 n，代表的数就是 n / 256
module fixmul (
    input  logic [15:0] a, b,
    output logic [15:0] y,          // 直接截掉低位
    output logic        ovf         // 整数部分装不下
);
    logic [31:0] full;

    assign full = a * b;            // (a/256) × (b/256) = full/65536：积有 16 位小数
    assign y    = full[23:8];       // 丢掉最低 8 位小数，回到 Q8.8
    assign ovf  = |full[31:24];     // 整数部分只留了低 8 位，更高的位有 1 就是溢出

    logic unused;
    assign unused = &{1'b0, full[7:0]};
endmodule
