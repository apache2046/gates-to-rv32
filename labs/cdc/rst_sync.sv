// 复位同步器：异步有效，同步撤销。
// arst_n 一变低，rst_n 立刻跟着低，不用等时钟；arst_n 变高之后，rst_n 要等两个 clk 沿，跟着时钟一起变高。
// 每个时钟域各放一个，域里的触发器都用它给的 rst_n，不直接用 arst_n。
module rst_sync (
    input  logic clk,
    input  logic arst_n,                    // 来自引脚：什么时候撤销，和 clk 没有关系
    output logic rst_n
);
    logic r1;

    // 第一级的数据端接死 1：复位一松开，1 就一级一级走过来
    dffr u1 (.clk(clk), .rst_n(arst_n), .d(1'b1), .q(r1));
    dffr u2 (.clk(clk), .rst_n(arst_n), .d(r1),   .q(rst_n));
endmodule
