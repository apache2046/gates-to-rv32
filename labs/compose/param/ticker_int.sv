// 每 DIV 个周期给一个 tick。参数写明是整数
module ticker #(
    parameter int DIV = 10
) (
    input  logic clk,
    input  logic rst,
    output logic tick
);
    logic [15:0] cnt;

    assign tick = (cnt == 16'(DIV - 1));

    always_ff @(posedge clk) begin
        if (rst || tick) cnt <= '0;
        else             cnt <= cnt + 1'b1;
    end
endmodule
