// 练习 slowwdt 的参考答案：时钟只有一个，“慢”用使能来表示
module wdt #(
    parameter int N = 8
) (
    input  logic clk,
    input  logic rst,
    input  logic kick,
    output logic bark
);
    logic [2:0]   div;
    logic         tick;                    // 每 8 个周期有一个周期是 1
    logic [N-1:0] cnt;

    assign tick = (div == 3'd7);

    always_ff @(posedge clk) begin
        if (rst || kick) begin             // 清零不用再等慢时钟，kick 也就不必先记下来
            div <= '0;
            cnt <= '0;
        end else begin
            div <= div + 1'b1;
            if (tick && !bark) cnt <= cnt + 1'b1;
        end
    end

    assign bark = &cnt;
endmodule
