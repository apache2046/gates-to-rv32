// 一级带有效标志的寄存器
module stage (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [7:0] in_data,
    output logic       out_valid,
    output logic [7:0] out_data
);
    always_ff @(posedge clk) begin
        if (in_valid) out_valid <= 1'b1;
        else if (out_valid) out_valid <= 1'b0;
    end

    always_ff @(posedge clk) begin
        if (rst)           out_data <= 8'h00;
        else if (in_valid) out_data <= in_data;
    end
endmodule
