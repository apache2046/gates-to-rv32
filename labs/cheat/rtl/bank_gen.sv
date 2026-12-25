// 同样的 N 个寄存器。循环写在 always_ff 外面，用 genvar，生成 N 个 always_ff
module bank_gen #(
    parameter int N = 4
) (
    input  logic              clk,
    input  logic [N-1:0]      en,
    input  logic [7:0]        d,
    output logic [N-1:0][7:0] q
);
    for (genvar i = 0; i < N; i++) begin : g_reg
        always_ff @(posedge clk)
            if (en[i]) q[i] <= d;
    end
endmodule
