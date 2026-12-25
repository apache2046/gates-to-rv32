// 练习 sfifo：同步 FIFO，一个时钟，一边写一边读
//   1. push = 1 而且没有满：在时钟沿把 wdata 存进去。满的时候 push 不起作用，
//      哪怕同一个周期正好有人读走一个（full 只看寄存器，不看这个周期的 pop）。
//   2. pop = 1 而且没有空：在时钟沿丢掉队首。空的时候 pop 不起作用。
//   3. 没有空的时候，rdata 一直是队首的数据，不需要先给 pop（first-word fall-through）。
//   4. 正好能存 DEPTH 个，一个都不能少。DEPTH 是 2 的幂，不小于 2。
//   5. 复位之后是空的。存储的内容不用清。
module sfifo #(
    parameter int W     = 8,
    parameter int DEPTH = 16
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         push,
    input  logic [W-1:0] wdata,
    output logic         full,
    input  logic         pop,
    output logic [W-1:0] rdata,
    output logic         empty
);
    // 删掉下面三行，写你自己的
    assign full  = 1'b0;
    assign empty = 1'b1;
    assign rdata = '0;
endmodule
