// 任意宽度的超前进位加法器。进位网络用递归写成：N 位的网络 = 四个 N/4 位的网络 + 上面一个 lcu4
module cla_net #(
    parameter int N = 16                    // 必须是 4 的幂
) (
    input  logic [N-1:0] g, p,
    input  logic         c0,
    output logic [N-1:0] c,                 // 进入每一位的进位
    output logic         gg, pp
);
    if (N == 4) begin : g_leaf
        assign c[0] = c0;
        lcu4 u (.g(g), .p(p), .c0(c0), .c(c[3:1]), .gg(gg), .pp(pp));
    end else begin : g_node
        localparam int Q = N / 4;
        logic [3:0] gk, pk, ck;             // 四个小网络各自的产生、传播、进位
        assign ck[0] = c0;
        lcu4 top (.g(gk), .p(pk), .c0(c0), .c(ck[3:1]), .gg(gg), .pp(pp));
        for (genvar k = 0; k < 4; k++) begin : g_quarter
            cla_net #(.N(Q)) u (.g(g[Q*k +: Q]), .p(p[Q*k +: Q]), .c0(ck[k]),
                                .c(c[Q*k +: Q]), .gg(gk[k]), .pp(pk[k]));
        end
    end
endmodule

module cla #(
    parameter int N = 16
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    localparam int M = 4 ** (($clog2(N) + 1) / 2);      // 补齐到 4 的幂，多出来的位是 0 + 0
    logic [M-1:0] g, p, c;
    logic         g_all, p_all;

    assign g = M'(a & b);
    assign p = M'(a ^ b);
    cla_net #(.N(M)) net (.g(g), .p(p), .c0(cin), .c(c), .gg(g_all), .pp(p_all));

    // 补出来的那几位里，进位正好走到第 N 位，就是 cout；没有补位时，由整块的 g 和 p 算出来
    logic [M:0] cx;
    assign cx   = {g_all | (p_all & cin), c};
    assign cout = cx[N];
    assign sum  = p[N-1:0] ^ c[N-1:0];
endmodule
