// PWM：计数器不停地转圈，数得比 duty 小的时候输出 1。一圈是 2 的 W 次方个周期，其中 duty 个周期是高电平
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
            out <= (cnt < duty);       // 比较的结果再存一级寄存器：输出只在时钟沿变，没有毛刺
        end
    end
endmodule
