// W 位数据延迟 N 拍：流水线里让控制信号陪着数据走，就用它
module delay_n #(
    parameter int W = 8,
    parameter int N = 3
) (
    input  logic         clk,
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
    logic [N-1:0][W-1:0] pipe;                  // N 级，每级 W 位；pipe[0] 是最新的

    always_ff @(posedge clk)
        pipe <= (N*W)'({pipe, d});              // 整体向高位挪一级，新的放进 pipe[0]

    assign q = pipe[N-1];
endmodule
