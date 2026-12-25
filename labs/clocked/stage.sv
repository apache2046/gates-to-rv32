// 一级带有效标志的寄存器：valid 有复位，data 没有。
// 约定：out_valid 为 0 时谁也不许看 out_data，所以它这时是什么都无所谓
module stage (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [7:0] in_data,
    output logic       out_valid,
    output logic [7:0] out_data
);
    always_ff @(posedge clk) begin
        if (rst) out_valid <= 1'b0;
        else     out_valid <= in_valid;
    end

    always_ff @(posedge clk) begin
        if (in_valid) out_data <= in_data;
    end
endmodule
