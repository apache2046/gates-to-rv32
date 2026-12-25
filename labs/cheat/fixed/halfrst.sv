// 不需要复位的寄存器，另写一个 always_ff
module halfrst (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [7:0] in_data,
    output logic       valid,
    output logic [7:0] data
);
    always_ff @(posedge clk) begin
        if (rst) valid <= 1'b0;
        else     valid <= in_valid;
    end

    always_ff @(posedge clk)
        data <= in_data;
endmodule
