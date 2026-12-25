// 里程碑 1 的另一种写法：中间没有 FIFO，靠 uart_rx 自己存的那一个字节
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

    assign tx_valid = rx_valid;                         // 直接接过去
    assign tx_data  = rx_data;
    assign rx_ready = tx_ready;

    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_tx (
        .clk, .rst,
        .valid(tx_valid), .ready(tx_ready), .data(tx_data), .tx
    );

    logic unused;
    assign unused = &{1'b0, frame_err, overrun};        // 坏掉的字节，回声里就是没有它
endmodule
