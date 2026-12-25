// 串口回显：从 rx 收到什么字节，就从 tx 原样发回去。
// 没有一行新电路，只是把三个做过的模块接起来：接收器（fsmd）→ FIFO（stream）→ 发送器（fsm）。
// 两个方向的波特率可以不同。
module echo #(
    parameter int RX_CPB = 16,          // 接收方向，每一位占多少个时钟周期
    parameter int TX_CPB = 16,          // 发送方向
    parameter int DEPTH  = 4
) (
    input  logic clk,
    input  logic rst,
    input  logic rx,
    output logic tx,
    output logic overflow,              // 高一个周期：回显跟不上，刚收到的字节丢了
    output logic frame_err              // 高一个周期：停止位不对，这个字节没有要
);
    logic       in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;

    assign out_ready = 1'b1;

    uart_rx #(.CLKS_PER_BIT(RX_CPB)) u_rx (
        .clk(clk), .rst(rst), .rx(rx),
        .valid(in_valid), .data(in_data), .ready(in_ready),
        .frame_err(frame_err), .overrun(overflow));

    fifo #(.WIDTH(8), .DEPTH(DEPTH)) u_fifo (
        .clk(clk), .rst(rst),
        .in_valid(in_valid),   .in_ready(in_ready),   .in_data(in_data),
        .out_valid(out_valid), .out_ready(out_ready), .out_data(out_data));

    uart_tx #(.CLKS_PER_BIT(TX_CPB)) u_tx (
        .clk(clk), .rst(rst),
        .valid(out_valid), .data(out_data), .ready(),
        .tx(tx));
endmodule
