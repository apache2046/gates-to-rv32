// 同步复位，复位值可以不是 0
module dff_rst (
    input  logic       clk,
    input  logic       rst,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk) begin
        if (rst) q <= 8'hFF;
        else     q <= d;
    end
endmodule
