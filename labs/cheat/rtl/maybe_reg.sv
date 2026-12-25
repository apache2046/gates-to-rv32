// generate if：参数决定要不要这一级寄存器。两支里只有一支会变成电路，另一支等于没写
module maybe_reg #(
    parameter bit PIPE = 1'b1,
    parameter int W    = 8
) (
    input  logic         clk,
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
    if (W < 1) begin : g_check                  // 参数检查：不合法就在展开时报错停下
        $error("maybe_reg：W 至少是 1");
    end

    if (PIPE) begin : g_pipe                    // 每一支都要起名字，报告里才找得到
        always_ff @(posedge clk) q <= d;
    end else begin : g_wire
        assign q = d;
    end
endmodule
