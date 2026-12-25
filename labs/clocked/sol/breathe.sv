// 呼吸灯。亮度一格一格升到最亮，再一格一格降到全灭，来回不停
module breathe #(
    parameter int W = 8                  // 亮度有 2 的 W 次方档
) (
    input  logic clk,
    input  logic rst,
    output logic led
);
    logic [W-1:0] duty, cnt;
    logic         round;

    pwm #(.W(W)) u_pwm (.clk(clk), .rst(rst), .duty(duty), .out(led));

    always_ff @(posedge clk) begin
        if (rst) cnt <= '0;
        else     cnt <= cnt + 1'b1;
    end
    assign round = &cnt;

    // down：现在往下走。到了端点，这一步就要按新方向走，所以先用组合逻辑算出“这一步往哪边”
    logic down, down_next;
    always_comb begin
        down_next = down;
        if (duty == '1)      down_next = 1'b1;
        else if (duty == '0) down_next = 1'b0;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            duty <= '0;
            down <= 1'b0;
        end else if (round) begin
            down <= down_next;
            duty <= down_next ? duty - 1'b1 : duty + 1'b1;
        end
    end
endmodule
