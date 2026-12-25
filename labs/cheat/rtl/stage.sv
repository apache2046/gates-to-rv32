// 一级流水：valid 要复位，data 不用。约定 out_valid 为 0 时没有人看 out_data
module stage #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    input  logic [W-1:0] in_data,
    output logic         out_valid,
    output logic [W-1:0] out_data
);
    always_ff @(posedge clk) begin
        if (rst) out_valid <= 1'b0;
        else     out_valid <= in_valid;
    end

    always_ff @(posedge clk)
        if (in_valid) out_data <= in_data;      // 没有数据的那一拍不更新，省一点翻转的功耗
endmodule
