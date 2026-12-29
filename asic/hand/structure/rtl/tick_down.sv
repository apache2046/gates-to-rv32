// 从 N − 1 数到 0，再装回 N − 1
module tick #(parameter int N = 868, localparam int W = $clog2(N)) (
    input  logic clk,
    input  logic rst,
    output logic tick
);
    logic [W-1:0] q;
    assign tick = q == '0;
    always_ff @(posedge clk) q <= (rst || tick) ? W'(N - 1) : q - 1'b1;
endmodule
