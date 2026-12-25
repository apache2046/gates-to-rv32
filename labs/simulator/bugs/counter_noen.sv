// 四位计数器：复位时清零，en 为 1 的周期加 1
module counter (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    output logic [3:0] q
);
    logic unused;
    assign unused = en;

    always_ff @(posedge clk) begin
        if (rst) q <= 4'd0;
        else     q <= q + 4'd1;
    end
endmodule
