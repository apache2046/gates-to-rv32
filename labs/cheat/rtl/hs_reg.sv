// 握手寄存器：隔断 valid 和 data 的路径；ready 仍然是组合逻辑，从下游一直通到上游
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
    assign in_ready = !out_valid || out_ready;  // 空着，或者里面这一个本拍就要被取走

    always_ff @(posedge clk) begin
        if (rst)           out_valid <= 1'b0;
        else if (in_ready) out_valid <= in_valid;
    end

    always_ff @(posedge clk)
        if (in_ready && in_valid) out_data <= in_data;
endmodule
