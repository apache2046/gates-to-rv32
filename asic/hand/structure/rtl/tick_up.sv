// 从 0 数到 N − 1，再回到 0
module tick #(parameter int N = 868, localparam int W = $clog2(N)) (
    input  logic clk,
    input  logic rst,
    output logic tick
);
    logic [W-1:0] q;
    assign tick = q == W'(N - 1);
    always_ff @(posedge clk) q <= (rst || tick) ? '0 : q + 1'b1;
endmodule
