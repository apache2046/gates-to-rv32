// 里程碑 1：收到什么，就原样送回什么。
// 用现成的零件：uart_rx（labs/fsmd）、uart_tx（labs/fsm）、fifo（labs/stream），编译的时候已经带上了。
module echo #(
    parameter int CLKS_PER_BIT = 104        // 每一位占几个时钟周期
) (
    input  logic clk,
    input  logic rst,
    input  logic rx,
    output logic tx
);
    assign tx = 1'b1;                       // 换成你的电路
endmodule
