// 参考答案：第 g 路要一条 g 级的移位寄存器，长度各不相同，所以放在 generate 循环里，一路一条
module skew #(
    parameter int N = 4
) (
    input  logic           clk,
    input  logic [8*N-1:0] in,
    output logic [8*N-1:0] out
);
    for (genvar g = 0; g < N; g++) begin : g_lane
        if (g == 0) begin : g_now
            assign out[7:0] = in[7:0];
        end else begin : g_later
            logic [8*g-1:0] line;                  // 新的字节从低处进来，过 g 个周期到达最高处
            always_ff @(posedge clk) line <= (8*g)'({line, in[8*g +: 8]});
            assign out[8*g +: 8] = line[8*g-1 -: 8];
        end
    end
endmodule
