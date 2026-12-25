// 可装载、可加减的计数器：四种动作写成 if 链，排在前面的优先
module updown #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         load,
    input  logic [W-1:0] init,
    input  logic         up,
    input  logic         down,
    output logic [W-1:0] cnt
);
    always_ff @(posedge clk) begin
        if (rst)              cnt <= '0;
        else if (load)        cnt <= init;
        else if (up && !down) cnt <= cnt + 1'b1;
        else if (down && !up) cnt <= cnt - 1'b1;    // 同时按下或都没按：不变
    end
endmodule
