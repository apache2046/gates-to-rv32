// Sklansky 前缀加法器：每一层对半分，左半块的每一位都去合并右半块的头
module sklansky #(
    parameter int N = 16
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    localparam int L = $clog2(N);
    logic [N-1:0] g [L+1];
    logic [N-1:0] p [L+1];

    assign p[0] = a ^ b;
    assign g[0] = (a & b) | (p[0] & N'(cin));

    for (genvar k = 0; k < L; k++) begin : g_level
        for (genvar i = 0; i < N; i++) begin : g_bit
            if ((i >> k) % 2 == 1) begin : g_merge      // 每 2^(k+1) 位一块，i 在左半边
                localparam int J = (i >> k << k) - 1;   // 右半块最左边的那一位
                assign g[k+1][i] = g[k][i] | (p[k][i] & g[k][J]);
                assign p[k+1][i] = p[k][i] & p[k][J];
            end else begin : g_keep                     // 照抄
                assign g[k+1][i] = g[k][i];
                assign p[k+1][i] = p[k][i];
            end
        end
    end

    assign sum  = p[0] ^ {g[L][N-2:0], cin};
    assign cout = g[L][N-1];
endmodule
