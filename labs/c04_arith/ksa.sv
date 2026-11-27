// Kogge-Stone 并行前缀加法器：用 log2(N) 层逻辑同时算出所有进位。N 取 2 的幂。
module ksa #(
    parameter int N = 8
) (
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    localparam int L = $clog2(N);

    // g[k][i]：经过 k 层合并后，“以第 i 位为最高位的一段”自己会不会产生进位
    // p[k][i]：这一段会不会把从下面来的进位原样传上去
    logic [L:0][N-1:0] g, p;

    assign g[0] = a & b;
    assign p[0] = a ^ b;

    for (genvar k = 0; k < L; k++) begin : g_level
        for (genvar i = 0; i < N; i++) begin : g_bit
            if (i >= (1 << k)) begin : g_merge          // 和下面 2^k 位处的那一段合并，段长翻倍
                assign g[k+1][i] = g[k][i] | (p[k][i] & g[k][i - (1 << k)]);
                assign p[k+1][i] = p[k][i] & p[k][i - (1 << k)];
            end else begin : g_pass                     // 这一段已经顶到第 0 位了
                assign g[k+1][i] = g[k][i];
                assign p[k+1][i] = p[k][i];
            end
        end
    end

    // 进入第 i+1 位的进位：第 0..i 位这一整段产生了进位，或者把 cin 传了上来
    logic [N:0] c;
    assign c[0] = cin;
    for (genvar i = 0; i < N; i++) begin : g_carry
        assign c[i+1] = g[L][i] | (p[L][i] & cin);
    end

    assign sum  = p[0] ^ c[N-1:0];
    assign cout = c[N];
endmodule
