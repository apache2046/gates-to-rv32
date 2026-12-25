// 练习 breathe：呼吸灯。亮度一格一格升到最亮，再一格一格降到全灭，来回不停
module breathe #(
    parameter int W = 8                  // 亮度有 2 的 W 次方档
) (
    input  logic clk,
    input  logic rst,
    output logic led
);
    // 已经接好：pwm 按 duty 发光；cnt 和 pwm 里面的计数器同步，round 在每圈的最后一个周期为 1
    logic [W-1:0] duty, cnt;
    logic         round;

    pwm #(.W(W)) u_pwm (.clk(clk), .rst(rst), .duty(duty), .out(led));

    always_ff @(posedge clk) begin
        if (rst) cnt <= '0;
        else     cnt <= cnt + 1'b1;
    end
    assign round = &cnt;

    // 你来写：每来一个 round，duty 走一格。从 0 开始往上走，走到最大（全 1）掉头，走到 0 再掉头。
    // 需要一个寄存器记住现在是往上还是往下
    always_ff @(posedge clk) begin
        if (rst)        duty <= '0;
        else if (round) duty <= duty + 1'b1;
    end
endmodule
