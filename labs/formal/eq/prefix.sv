// Kogge-Stone 前缀加法器：手写的进位网络，每一层让每一位都合并一次，跨度 1、2、4 ……
// BUG = 1 时最后一层少合并了一位：只有进位要跑完最长一段路的时候才会错
module adder #(
    parameter int N   = 32,
    parameter bit BUG = 1'b0
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    localparam int L = $clog2(N);
    logic [N-1:0] g [L+1];                              // g[k][i]：过了 k 层，从第 i 位往右那一段会不会产生进位
    logic [N-1:0] p [L+1];                              // p[k][i]：那一段会不会把进位传过去

    assign p[0] = a ^ b;
    assign g[0] = (a & b) | (p[0] & N'(cin));

    for (genvar k = 0; k < L; k++) begin : g_level
        logic [N-1:0] far;                              // 右边 2^k 位处的那一段
        assign far    = g[k] << 2**k;
        assign g[k+1] = g[k] | (p[k] & (BUG && k == L - 1 ? far & ~(N'(1) << (N - 1)) : far));
        assign p[k+1] = p[k] & (p[k] << 2**k);
    end

    assign sum  = p[0] ^ {g[L][N-2:0], cin};
    assign cout = g[L][N-1];
endmodule
