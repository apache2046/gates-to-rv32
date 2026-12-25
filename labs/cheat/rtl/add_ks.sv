// 并行前缀加法器（Kogge-Stone）：循环体里两行就是一级。跨度 1、2、4、8……，log2(W) 级之后每一位都有了进位
module add_ks #(
    parameter int W = 32
) (
    input  logic [W-1:0] a,
    input  logic [W-1:0] b,
    input  logic         cin,
    output logic [W-1:0] s,
    output logic         cout
);
    logic [W-1:0] half, g, p;
    assign half = a ^ b;                        // 不算进位的和，也是“会不会把进位传过去”

    always_comb begin
        g = (a & b) | (half & W'(cin));         // 会不会自己产生进位；cin 只落在第 0 位
        p = half;
        for (int k = 0; k < $clog2(W); k++) begin
            g = g | (p & (g << (1 << k)));      // 和低 2^k 位的那一段合并
            p = p & (p << (1 << k));
        end
    end

    assign s    = half ^ W'({g, cin});          // 第 i 位异或第 i-1 位以下送来的进位
    assign cout = g[W-1];
endmodule
