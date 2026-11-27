// 复位同步器：异步拉起，同步撤销。
// arst_n 一拉低，rst_n 立刻跟着变低，不需要时钟；
// arst_n 松开之后，rst_n 要等两个时钟沿才松开，而且松开的时刻紧跟在时钟沿后面。
module rst_sync (
    input  logic clk,
    input  logic arst_n,        // 外面来的复位，低有效，什么时候松开和 clk 无关
    output logic rst_n          // 给 clk 这个时钟域里所有触发器用的复位
);
    logic m;

    always_ff @(posedge clk or negedge arst_n) begin
        if (!arst_n) begin
            m     <= 1'b0;
            rst_n <= 1'b0;
        end else begin
            m     <= 1'b1;      // 第一级的输入接的是常数 1
            rst_n <= m;
        end
    end
endmodule
