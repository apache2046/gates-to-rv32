// 练习 gray：4 位二进制和格雷码互相转换，两个方向各一份
module gray (
    input  logic [3:0] bin,         // 二进制 → 格雷码
    output logic [3:0] g,
    input  logic [3:0] g_in,        // 格雷码 → 二进制
    output logic [3:0] bin_out
);
    assign g       = bin;           // 换成正确的写法
    assign bin_out = g_in;          // 换成正确的写法；用 always_comb 加 for 也可以
endmodule
