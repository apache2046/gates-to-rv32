// Kogge-Stone 前缀加法器：每一层让每一位都合并一次，跨度 1、2、4 ……
module koggestone #(
    parameter int N = 16
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    localparam int L = $clog2(N);           // 要合并几层
    logic [N-1:0] g [L+1];                  // g[k][i]：过了 k 层，从第 i 位往右的那一段
    logic [N-1:0] p [L+1];

    assign p[0] = a ^ b;
    assign g[0] = (a & b) | (p[0] & N'(cin));           // cin 只并进第 0 位，后面不用再管它

    for (genvar k = 0; k < L; k++) begin : g_level      // 每一位都和右边 2^k 位处的那一段合并
        assign g[k+1] = g[k] | (p[k] & (g[k] << 2**k));
        assign p[k+1] = p[k] & (p[k] << 2**k);
    end

    assign sum  = p[0] ^ {g[L][N-2:0], cin};            // 进入第 i 位的进位，是第 i-1 位到底的 g
    assign cout = g[L][N-1];
endmodule
