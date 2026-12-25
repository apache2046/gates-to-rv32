// 16 位乘法切成 S 段（1 到 5）。第一段把 b 切成 2 的 S−1 次方份，各算一个部分积；
// 后面每一段把剩下的数两两相加，个数减半，最后剩一个
module mulcut #(
    parameter int S = 3
) (
    input  logic        clk,
    input  logic [15:0] a,
    input  logic [15:0] b,
    output logic [31:0] p
);
    localparam int N = 1 << (S - 1);         // 部分积的个数
    localparam int B = 16 / N;               // 每个部分积用到 b 的几位

    logic [15:0] a_q, b_q;
    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
    end

    // 第 k 段之后还剩 N >> k 个 32 位的数，全部拼在一个长向量 r 里
    for (genvar k = 0; k < S; k++) begin : g_seg
        localparam int M = N >> k;
        logic [32*M-1:0] r;
        for (genvar i = 0; i < M; i++) begin : g_num
            if (k == 0) begin : g_pp
                always_ff @(posedge clk)
                    r[32*i +: 32] <= (32'(a_q) * 32'(b_q[B*i +: B])) << (B * i);
            end else begin : g_add
                always_ff @(posedge clk)
                    r[32*i +: 32] <= g_seg[k-1].r[64*i +: 32] + g_seg[k-1].r[64*i+32 +: 32];
            end
        end
    end
    assign p = g_seg[S-1].r[31:0];
endmodule
