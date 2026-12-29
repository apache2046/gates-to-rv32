// 32 × 32 位乘法，两个操作数各自可以有符号，给出全部 64 位。工具这一边从这里开始
module mul32 (
    input  logic [31:0] a, b,
    input  logic        sa, sb,
    output logic [63:0] p
);
    logic signed [32:0] x, y;           // 多带一位符号，四种情形合成一次 33 位的有符号乘法
    assign x = {sa && a[31], a};
    assign y = {sb && b[31], b};
    assign p = 64'(x * y);
endmodule
