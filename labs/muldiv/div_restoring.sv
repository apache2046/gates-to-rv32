// 除法器，照竖式写：从最高位开始，每一步落下一位，试着减一次除数
module div_restoring #(
    parameter int N = 8
) (
    input  logic [N-1:0] a, b,
    output logic [N-1:0] q, r
);
    logic [N-1:0] rem [N+1];                    // rem[i+1] 进第 i 步，rem[i] 出第 i 步

    assign rem[N] = '0;
    for (genvar i = N - 1; i >= 0; i--) begin : g
        logic [N:0] cur, diff;                  // 多一位，给 diff 当符号位
        assign cur    = {rem[i+1], a[i]};       // 余数左移一位，右边落下被除数的一位
        assign diff   = cur - {1'b0, b};
        assign q[i]   = ~diff[N];               // 差不是负数：够减，这一位商 1
        assign rem[i] = q[i] ? diff[N-1:0]      // 够减：留下差
                             : cur[N-1:0];      // 不够减：恢复原来的数
    end
    assign r = rem[0];
endmodule
