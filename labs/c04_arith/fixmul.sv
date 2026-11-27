// 定点数乘法，格式 Q8.8：16 位里高 8 位是整数部分，低 8 位是小数部分。
// 也就是说，这 16 位当整数读出来是 n，它代表的数是 n / 256。
module fixmul (
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [15:0] y
);
    logic [31:0] full;

    assign full = a * b;            // (a/256) × (b/256) = full / 65536：积有 16 位小数
    assign y    = full[23:8];       // 丢掉最低的 8 位小数，回到 Q8.8；最高 8 位装不下的也丢掉了

    logic unused;
    assign unused = &{1'b0, full[31:24], full[7:0]};
endmodule
