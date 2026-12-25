// 累加器：每个周期把 x 加进 sum
module acc (
    input  logic        clk,
    input  logic        rst,
    input  logic [15:0] x,
    output logic [31:0] sum
);
    logic [31:0] mid;
    always_ff @(posedge clk) begin
        if (rst) begin
            mid <= '0;
            sum <= '0;
        end else begin
            mid <= sum + 32'(x);
            sum <= mid;
        end
    end
endmodule
