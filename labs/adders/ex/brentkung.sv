// 练习：Brent-Kung 前缀加法器
//   要求：N = 32 时，照字面翻译成门，最多 20 级，不超过 240 个门；不许用 +。
//   头和尾都写好了，中间的合并由你来写。每一层先照抄，再改掉该合并的那些位。
module brentkung #(
    parameter int N = 32
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    localparam int L = $clog2(N);
    logic [N-1:0] g [2*L];                  // 第 0 层是输入；第 1 到 L 层往上收，第 L+1 到 2L-1 层往下补
    logic [N-1:0] p [2*L];

    assign p[0] = a ^ b;
    assign g[0] = (a & b) | (p[0] & N'(cin));

    for (genvar k = 0; k < 2*L - 1; k++) begin : g_level
        for (genvar i = 0; i < N; i++) begin : g_bit
            // 第 k 层里，哪些 i 要合并？和哪一位合并？现在全都照抄
            assign g[k+1][i] = g[k][i];
            assign p[k+1][i] = p[k][i];
        end
    end

    assign sum  = p[0] ^ {g[2*L-1][N-2:0], cin};
    assign cout = g[2*L-1][N-1];
endmodule
