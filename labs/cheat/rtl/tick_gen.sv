// 每 N 个周期给出一个周期宽的脉冲。把它接到别处的 en，不要拿计数器的某一位当时钟
module tick_gen #(
    parameter  int N = 100,
    localparam int W = (N > 1) ? $clog2(N) : 1  // N = 1 时 $clog2 是 0，至少留一位
) (
    input  logic clk,
    input  logic rst,
    output logic tick
);
    logic [W-1:0] cnt;
    assign tick = (cnt == W'(N - 1));

    always_ff @(posedge clk) begin
        if (rst || tick) cnt <= '0;
        else             cnt <= cnt + 1'b1;
    end
endmodule
