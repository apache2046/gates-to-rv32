// 累加器：每个周期把 x 加进 sum。sum 绕回来参与下一次相加，这是一个环
module acc (
    input  logic        clk,
    input  logic        rst,
    input  logic [15:0] x,
    output logic [31:0] sum
);
    always_ff @(posedge clk) begin
        if (rst) sum <= '0;
        else     sum <= sum + 32'(x);
    end
endmodule
