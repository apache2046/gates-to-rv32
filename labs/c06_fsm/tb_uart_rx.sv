// 环回测试：本章的 uart_tx 发，待完成的 uart_rx 收
`timescale 1ns/1ps
module tb_uart_rx;
    localparam int CPB = 8;

    logic       clk = 1'b0;
    logic       rst, tx_valid, tx_ready, line, rx_valid;
    logic [7:0] tx_data, rx_data;
    string      msg = "Hello, RX";
    string      got = "";

    uart_tx #(.CLKS_PER_BIT(CPB)) u_tx (.clk, .rst, .valid(tx_valid), .data(tx_data), .ready(tx_ready), .tx(line));
    uart_rx #(.CLKS_PER_BIT(CPB)) dut  (.clk, .rst, .rx(line), .valid(rx_valid), .data(rx_data));

    always #5 clk = ~clk;

    always @(posedge clk) if (rx_valid) got = {got, string'(rx_data)};

    initial begin
        $dumpfile("build/uart_rx.vcd");
        $dumpvars(0, tb_uart_rx);
        rst = 1'b1; tx_valid = 1'b0; tx_data = 8'h00;
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < msg.len(); i++) begin
            @(negedge clk);
            tx_valid = 1'b1; tx_data = msg[i];
            do @(posedge clk); while (!tx_ready);
            @(negedge clk) tx_valid = 1'b0;
        end
        repeat (CPB * 12) @(posedge clk);            // 等最后一个字节走完
        if (got != msg) $fatal(1, "收到 \"%s\"，应为 \"%s\"", got, msg);
        $display("PASS  uart_rx：收到 \"%s\"", got);
        $finish;
    end
endmodule
