// 跳过进位加法器：每 K 位一组。整组都在传播的时候，进位走旁路，不必穿过这一组
module cskip #(
    parameter int N = 32,
    parameter int K = 4
) (
    input  logic [N-1:0] a, b,
    input  logic         cin,
    output logic [N-1:0] sum,
    output logic         cout
);
    logic [N/K:0] c;                        // c[k] 是进入第 k 组的进位
    assign c[0] = cin;
    assign cout = c[N/K];

    for (genvar k = 0; k < N/K; k++) begin : g_group
        logic [K-1:0] p;
        logic         co;
        assign p = a[K*k +: K] ^ b[K*k +: K];
        ripple #(.N(K)) r (.a(a[K*k +: K]), .b(b[K*k +: K]), .cin(c[k]),
                           .sum(sum[K*k +: K]), .cout(co));
        assign c[k+1] = (&p) ? c[k] : co;   // 全是 1：进来什么就出去什么
    end
endmodule
