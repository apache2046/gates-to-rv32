// 行波进位加法器：N 个全加器首尾相连。generate for 按参数复制电路
module add_rca #(
    parameter int N = 4
) (
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    input  logic         cin,
    output logic [N-1:0] s,
    output logic         cout
);
    logic [N:0] c;                              // c[i] 是送进第 i 位的进位，一共 N+1 根
    assign c[0] = cin;

    for (genvar i = 0; i < N; i++) begin : g_fa // 每一份有自己的名字：g_fa[0]、g_fa[1]……
        assign s[i]   = a[i] ^ b[i] ^ c[i];
        assign c[i+1] = (a[i] & b[i]) | (c[i] & (a[i] ^ b[i]));
    end

    assign cout = c[N];
endmodule
