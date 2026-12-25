// resets 的测试台：故意在两个时钟沿之间拉高 rst，看两只触发器各在什么时候清零
`timescale 1ns/1ps
module tb_resets;
    logic clk = 1'b0;
    logic rst, d, q_sync, q_async;

    resets dut (.clk(clk), .rst(rst), .d(d), .q_sync(q_sync), .q_async(q_async));

    always #5 clk = ~clk;

    task automatic check(input logic want_sync, input logic want_async, input string what);
        if (q_sync !== want_sync || q_async !== want_async) begin
            $display("FAIL  resets：%0t ns，q_sync=%b q_async=%b，应当是 %b %b", $time, q_sync, q_async, want_sync, want_async);
            $fatal(1, "%s", what);
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/resets.vcd");
        $dumpvars(0, tb_resets);
        rst = 1'b0; d = 1'b1;
        @(posedge clk); #1 check(1'b1, 1'b1, "两只都应当采到 d");            // 6 ns
        #6 rst = 1'b1;                                                       // 12 ns，两个沿中间
        #1 check(1'b1, 1'b0, "异步复位立刻生效，同步复位还要等");            // 13 ns
        @(posedge clk); #1 check(1'b0, 1'b0, "到了时钟沿，同步复位也生效");  // 16 ns
        #6 rst = 1'b0;                                                       // 22 ns
        @(posedge clk); #1 check(1'b1, 1'b1, "复位撤掉后应当重新采到 d");    // 26 ns
        #8;
        $display("PASS  resets");
        $finish;
    end
endmodule
