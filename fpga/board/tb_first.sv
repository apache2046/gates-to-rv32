// 把时钟说成 230 400 Hz，“一秒”就只有 23 万个周期。看灯的周期、串口的字
`timescale 1ns/1ps
module tb_first;
    logic clk = 1'b0, tx, led;
`ifdef BACK
    // 从位流读回来的电路：只有引脚，复位在里面自己做
    logic r, g, b;
    chip dut (.clk, .uart_rx(1'b1), .uart_tx(tx), .led_r(r), .led_g(g), .led_b(b));
    assign led = !g;                                            // 板子上的灯是低电平点亮
`else
    logic rst = 1'b1;
    first #(.CLK_HZ(230_400)) dut (.clk, .rst, .uart_tx(tx), .led);
    initial begin
        repeat (5) @(negedge clk);
        rst = 1'b0;
    end
`endif
    always #5 clk = ~clk;
    int    cycle = 0, rises = 0, last = 0;
    string got = "";
    always @(posedge clk) cycle++;
    always @(posedge led) begin
        if (rises > 0 && cycle - last != 230_400) $fatal(1, "FAIL  first：灯隔了 %0d 个周期才再亮，应当是 230400", cycle - last);
        last = cycle;
        rises++;
    end
    logic [7:0] c;
    initial begin
        while (got.len() < 34) begin
            @(negedge tx);
            repeat (3) @(posedge clk);                          // 每位 2 个周期：起始位过去，第 0 位的中间
            for (int i = 0; i < 8; i++) begin
                c[i] = tx;
                repeat (2) @(posedge clk);
            end
            got = {got, string'(c)};
        end
        if (got != "hello from fpga\015\012hello from fpga\015\012") $fatal(1, "FAIL  first：收到 %s", got);
        repeat (230_400) @(posedge clk);
        $display("PASS  first：两句话一字不差，灯亮了 %0d 次，每次隔 230400 个周期", rises);
        $finish;
    end
    initial begin
        #20_000_000;
        $fatal(1, "FAIL  first：等太久了，收到 %0d 个字符", got.len());
    end
endmodule
