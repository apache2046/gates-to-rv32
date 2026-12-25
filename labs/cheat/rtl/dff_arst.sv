// 异步复位（低有效）：敏感列表里多了 negedge rst_n。复位信号自己要先处理好，见“时钟域”
module dff_arst (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) q <= '0;                    // rst_n 一拉低立刻清零，不等时钟
        else        q <= d;
    end
endmodule
