// 练习 rst_sync：异步复位，同步撤销
//   arst_n 是芯片的复位引脚：低有效，什么时候变和 clk 没有关系，变的时候 clk 可能根本没在跳。
//   rst 给 clk 这个时钟域里的所有触发器用：高有效（本书的习惯）。
//   1. arst_n 一变低，rst 立刻变高，不需要等时钟。
//   2. arst_n 松开之后，rst 要等到第 2 个时钟上升沿才变低，而且只会紧跟在上升沿之后变。
module rst_sync (
    input  logic clk,
    input  logic arst_n,
    output logic rst
);
    // 下面这一行做到了第 1 条，没有做到第 2 条。换掉它
    assign rst = !arst_n;

    logic unused;
    assign unused = clk;
endmodule
