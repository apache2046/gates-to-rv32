// 复位分支里漏掉了 data
module halfrst_bad (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic [7:0] in_data,
    output logic       valid,
    output logic [7:0] data
);
    always_ff @(posedge clk) begin
        if (rst) valid <= 1'b0;
        else begin
            valid <= in_valid;
            data  <= in_data;
        end
    end
endmodule
