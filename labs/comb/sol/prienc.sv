// 任意宽度的优先编码器，编号大的优先
module prienc #(
    parameter  int N = 8,
    localparam int W = (N > 1) ? $clog2(N) : 1      // $clog2(1) 是 0，至少留 1 位
) (
    input  logic [N-1:0] req,
    output logic [W-1:0] idx,
    output logic         valid
);
    always_comb begin
        idx   = '0;
        valid = |req;
        for (int i = 0; i < N; i++)
            if (req[i]) idx = W'(i);
    end
endmodule
