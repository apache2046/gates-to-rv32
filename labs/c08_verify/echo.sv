// 串口回显：从 rx 收到什么字节，就从 tx 原样发回去。
// 没有新电路，只是把前两章的三个模块接起来：接收器（第 6 章的练习）→ FIFO（第 7 章）→ 发送器（第 6 章）。
// 两个方向的波特率可以不同：RX_CPB、TX_CPB 是各自每一位占多少个时钟周期。
module echo #(
    parameter int RX_CPB = 16,
    parameter int TX_CPB = 16,
    parameter int DEPTH  = 4
) (
    input  logic clk,
    input  logic rst,
    input  logic rx,
    output logic tx,
    output logic overflow           // 高一拍：FIFO 满的时候又收到一个字节，这个字节丢了
);
    logic       rx_valid;
    logic [7:0] rx_data;
    logic       in_ready, out_valid, out_ready;
    logic [7:0] out_data;

    uart_rx #(.CLKS_PER_BIT(RX_CPB)) u_rx (
        .clk(clk), .rst(rst), .rx(rx), .valid(rx_valid), .data(rx_data));

    // 接收器只有 valid，没有 ready：线上的字节不会等人。所以它后面一定要有缓冲
    fifo #(.WIDTH(8), .DEPTH(DEPTH)) u_fifo (
        .clk(clk), .rst(rst),
        .in_valid(rx_valid),   .in_ready(in_ready),   .in_data(rx_data),
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data));

    // FIFO 的读出端和发送器都是 valid / ready，直接对接
    uart_tx #(.CLKS_PER_BIT(TX_CPB)) u_tx (
        .clk(clk), .rst(rst), .valid(out_valid), .data(out_data), .ready(out_ready), .tx(tx));

    assign overflow = rx_valid && !in_ready;
endmodule
