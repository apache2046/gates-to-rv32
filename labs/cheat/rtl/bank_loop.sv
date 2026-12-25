// N 个寄存器，各有各的使能。循环写在一个 always_ff 里面，用 int
module bank_loop #(
    parameter int N = 4
) (
    input  logic              clk,
    input  logic [N-1:0]      en,
    input  logic [7:0]        d,
    output logic [N-1:0][7:0] q
);
    always_ff @(posedge clk)
        for (int i = 0; i < N; i++)
            if (en[i]) q[i] <= d;
endmodule
