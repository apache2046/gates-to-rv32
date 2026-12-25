// 整块 iCESugar 的小系统：通电，等它说话。加上 BACK，就换成从位流读回来的电路
`timescale 1ns/1ps
module tb_icesugar #(
    parameter RAM_INIT = ""
);
    logic clk = 1'b0, uart_tx, to_fpga, done, led_r, led_g, led_b;
    always #41.667 clk = ~clk;                              // 12 MHz
`ifdef BACK
    chip dut (.clk, .uart_rx(to_fpga), .uart_tx, .led_r, .led_g, .led_b);
`else
    icesugar #(.SOC(1'b1), .RAM_INIT(RAM_INIT)) dut (.clk, .uart_rx(to_fpga), .uart_tx, .led_r, .led_g, .led_b);
`endif
    pc #(.BAUD(57_600)) u_pc (.rx(uart_tx), .tx(to_fpga), .done);
    initial begin
        wait (done);
        $display("PASS  icesugar：程序在位流里，通电就说话，一字不差");
        $finish;
    end
    initial begin
        #200_000_000;
        begin $display("\nFAIL  icesugar：0.2 秒过去了，还没有说完"); $fatal(1); end
    end
endmodule
