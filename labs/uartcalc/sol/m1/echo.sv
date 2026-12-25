// 里程碑 1：收到什么，就原样送回什么
module echo #(
    parameter int CLKS_PER_BIT = 104
) (
    input  logic clk,
    input  logic rst,
    input  logic rx,
    output logic tx
);
    logic       rx_valid, rx_ready, frame_err, overrun;
    logic [7:0] rx_data;
    logic       tx_valid, tx_ready;
    logic [7:0] tx_data;

    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_rx (
        .clk, .rst, .rx,
        .valid(rx_valid), .ready(rx_ready), .data(rx_data), .frame_err, .overrun
    );

    fifo #(.WIDTH(8), .DEPTH(4)) u_fifo (
        .clk, .rst,
        .in_valid(rx_valid),  .in_ready(rx_ready),  .in_data(rx_data),
        .out_valid(tx_valid), .out_ready(tx_ready), .out_data(tx_data)
    );

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk, .rst,
        .valid(tx_valid), .ready(tx_ready), .data(tx_data), .tx
    );

    logic unused;
    assign unused = &{1'b0, frame_err, overrun};        // 坏掉的字节，回声里就是没有它
endmodule
