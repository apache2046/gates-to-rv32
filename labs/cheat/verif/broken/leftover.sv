// 故意写错的一份，用来检验测试台
module hs_reg #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    output logic         in_ready,
    input  logic [W-1:0] in_data,
    output logic         out_valid,
    input  logic         out_ready,
    output logic [W-1:0] out_data
);
    logic full;
    assign out_valid = full && in_valid;        // 要等后面来一个，才肯把手上这个交出去
    assign in_ready  = !full || out_ready;

    always_ff @(posedge clk) begin
        if (rst)                        full <= 1'b0;
        else if (in_valid && in_ready)  full <= 1'b1;
        if (in_valid && in_ready) out_data <= in_data;
    end
endmodule
