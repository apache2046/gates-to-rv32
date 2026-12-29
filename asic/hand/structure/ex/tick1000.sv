// 每 1000 个周期，tick 响一个周期。rst 之后，前 999 个周期不响，第 1000 个周期响
// 这一份是对的，但太大。中间的状态没有人看，不一定要按 0、1、2 的次序走
module tick (
    input  logic clk,
    input  logic rst,
    output logic tick
);
    logic [9:0] q;
    assign tick = q == '0;
    always_ff @(posedge clk) q <= (rst || tick) ? 10'd999 : q - 1'b1;
endmodule
