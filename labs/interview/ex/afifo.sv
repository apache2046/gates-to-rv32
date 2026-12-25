// 练习 afifo：异步 FIFO。写的一边用 wclk，读的一边用 rclk，两个时钟没有任何关系
//   1. 写：push = 1 而且没有满，在 wclk 的沿把 wdata 存进去。满的时候 push 不起作用。
//   2. 读：没有空的时候，rdata 一直是队首；pop = 1 而且没有空，在 rclk 的沿丢掉队首。空的时候 pop 不起作用。
//   3. full、empty 可以比实际情况晚几个周期才撤掉，但是绝不许反过来：满了没报满，或者空了没报空。
//      不读的时候，要能存进整整 DEPTH 个。
//   4. rcount 是读的一边看到的个数：可以比实际少，绝不许比实际多。
//   5. 指针过时钟域用给好的 sync2（一位一个），不要自己写同步器：它里面有“采到新值还是旧值说不准”的模型，
//      测试台靠它才抓得到错误。存储叫 mem，只有它里面的数据可以不经过同步器就给另一边用。
//   DEPTH 是 2 的幂，不小于 4。两边的复位会同时拉高，都保持几个周期。
module afifo #(
    parameter int W     = 8,
    parameter int DEPTH = 8
) (
    input  logic                   wclk,
    input  logic                   wrst,
    input  logic                   push,
    input  logic [W-1:0]           wdata,
    output logic                   full,
    input  logic                   rclk,
    input  logic                   rrst,
    input  logic                   pop,
    output logic [W-1:0]           rdata,
    output logic                   empty,
    output logic [$clog2(DEPTH):0] rcount
);
    logic [W-1:0] mem [DEPTH];

    // 删掉下面这几行，写你自己的
    assign full   = 1'b0;
    assign empty  = 1'b1;
    assign rdata  = mem[0];
    assign rcount = '0;

    logic unused;
    assign unused = &{wclk, wrst, push, wdata, rclk, rrst, pop};
endmodule
