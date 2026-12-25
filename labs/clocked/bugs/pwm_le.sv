// PWM：计数器不停地转圈，和 duty 比大小
module pwm #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [W-1:0] duty,
    output logic         out
);
    logic [W-1:0] cnt;

    always_ff @(posedge clk) begin
        if (rst) begin
            cnt <= '0;
            out <= 1'b0;
        end else begin
            cnt <= cnt + 1'b1;
            out <= (cnt <= duty);
        end
    end
endmodule
