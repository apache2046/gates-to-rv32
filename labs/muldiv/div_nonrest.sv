// 除法器，不恢复余数：减过了头也不退回来，下一步改成加，正好补上
module div_nonrest #(
    parameter int N = 8
) (
    input  logic [N-1:0] a, b,
    output logic [N-1:0] q, r
);
    logic [N:0] rem [N+1];                      // 有符号数，最高位是 1 就是负的

    assign rem[N] = '0;
    for (genvar i = N - 1; i >= 0; i--) begin : g
        logic       neg;                        // 上一步欠着一个 b
        logic [N:0] cur;
        assign neg    = rem[i+1][N];
        assign cur    = {rem[i+1][N-1:0], a[i]};
        assign rem[i] = neg ? cur + {1'b0, b} : cur - {1'b0, b};
        assign q[i]   = ~rem[i][N];
    end
    assign r = rem[0][N] ? rem[0][N-1:0] + b : rem[0][N-1:0];       // 最后还欠着，才加回来一次
endmodule
