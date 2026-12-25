// Brent-Kung 前缀加法器：先两两合并收成一棵树，再从大到小把中间的位补齐
module brentkung #(
    parameter int N = 32
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    localparam int L = $clog2(N);
    logic [N-1:0] g [2*L];                  // 第 1 到 L 层往上收，第 L+1 到 2L-1 层往下补
    logic [N-1:0] p [2*L];

    assign p[0] = a ^ b;
    assign g[0] = (a & b) | (p[0] & N'(cin));

    for (genvar k = 0; k < 2*L - 1; k++) begin : g_level
        localparam bit UP = (k < L);
        localparam int D  = UP ? 2**k : 2**(2*L-2-k);   // 跨度：1、2 … N/2，再 N/4 … 2、1
        for (genvar i = 0; i < N; i++) begin : g_bit
            // 收：每 2D 位一块，最左边那一位合并。补：每块正中间那一位合并，最右边一块已经到底
            if (UP ? (i % (2*D) == 2*D-1) : (i % (2*D) == D-1 && i >= 2*D)) begin : g_merge
                assign g[k+1][i] = g[k][i] | (p[k][i] & g[k][i-D]);
                assign p[k+1][i] = p[k][i] & p[k][i-D];
            end else begin : g_keep
                assign g[k+1][i] = g[k][i];
                assign p[k+1][i] = p[k][i];
            end
        end
    end

    assign sum  = p[0] ^ {g[2*L-1][N-2:0], cin};
    assign cout = g[2*L-1][N-1];
endmodule
