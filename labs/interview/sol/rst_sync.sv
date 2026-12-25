// rst_sync 的参考答案：两只带异步置位的触发器，第一只的 D 接常数 0
module rst_sync (
    input  logic clk,
    input  logic arst_n,
    output logic rst
);
    logic m;                             // 第一级：松开的时刻如果正好撞上时钟沿，只有它可能犹豫

    always_ff @(posedge clk or negedge arst_n) begin
        if (!arst_n) begin
            m   <= 1'b1;                 // 复位来了：两只立刻置 1，不看时钟
            rst <= 1'b1;
        end else begin
            m   <= 1'b0;                 // 复位松开：这个 0 走两个时钟沿，才到得了 rst
            rst <= m;
        end
    end
endmodule
