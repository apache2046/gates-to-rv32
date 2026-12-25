// 选择进位加法器：每 K 位一组，两种进位各算一遍，等真的进位来了再挑一份。N 是 K 的整数倍
module csel #(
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
        logic [K-1:0] s0, s1;               // 假设进位是 0 的和，假设进位是 1 的和
        logic         c0, c1;
        ripple #(.N(K)) if0 (.a(a[K*k +: K]), .b(b[K*k +: K]), .cin(1'b0), .sum(s0), .cout(c0));
        ripple #(.N(K)) if1 (.a(a[K*k +: K]), .b(b[K*k +: K]), .cin(1'b1), .sum(s1), .cout(c1));
        assign sum[K*k +: K] = c[k] ? s1 : s0;
        assign c[k+1]        = c[k] ? c1 : c0;
    end
endmodule
