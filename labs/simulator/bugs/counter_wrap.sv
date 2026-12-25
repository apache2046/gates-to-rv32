// 四位计数器：复位时清零，en 为 1 的周期加 1
module counter (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    output logic [3:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= 4'd0;
        else if (en) q <= {1'b0, q[2:0] + 3'd1};
    end
endmodule
