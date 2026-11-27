// 门级仿真的测试台：被测的不再是我们写的 RTL，而是 Yosys 综合出来的网表（LUT4、触发器、块 RAM……）。
// 顶层只有时钟、串口和 LED 三样引脚，所以这里和真实的板子一样：只能看串口线上出来了什么。
`timescale 1ns/1ps
module tb_gate;
    localparam int CLKS_PER_BIT = 4;                   // 网表是按这个值综合的（make gatesim 里指定）

    logic       clk = 1'b0;
    logic       uart_txd;
    logic [7:0] led;

    top dut (.clk, .uart_txd, .led);

    always #20 clk = ~clk;                             // 25 MHz

    // 串口终端：和第 15 章的一样
    logic [7:0] ch;
    always begin
        @(negedge uart_txd);
        repeat (CLKS_PER_BIT + CLKS_PER_BIT / 2) @(posedge clk);
        for (int i = 0; i < 8; i++) begin
            ch[i] = uart_txd;
            repeat (CLKS_PER_BIT) @(posedge clk);
        end
        $write("%c", ch);
    end

    int max_cycles = 6000;
    initial begin
        void'($value$plusargs("max=%d", max_cycles));
        repeat (max_cycles) @(posedge clk);
        $display("（门级仿真：跑了 %0d 个周期）", max_cycles);
        $finish;
    end
endmodule
