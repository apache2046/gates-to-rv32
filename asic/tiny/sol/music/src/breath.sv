// 呼吸灯：8 位 PWM，亮度从 0 走到 255 再走回来。
// 100 kHz 的时钟下，PWM 是 391 Hz，一个来回 2.6 秒。
module breath (
    input  logic clk,
    input  logic rst,
    output logic led
);
    logic [7:0] pwm, level;
    logic       half, down;     // 每两个 PWM 周期亮度走一步；down = 1 时在变暗

    always_ff @(posedge clk) begin
        if (rst) begin
            pwm <= 8'd0;
            level <= 8'd0;
            half <= 1'b0;
            down <= 1'b0;
            led <= 1'b0;
        end else begin
            pwm <= pwm + 8'd1;
            led <= pwm < level;
            if (pwm == 8'd255) begin
                half <= !half;
                if (half) begin
                    level <= down ? level - 8'd1 : level + 8'd1;
                    if (level == (down ? 8'd1 : 8'd254)) down <= !down;
                end
            end
        end
    end
endmodule
