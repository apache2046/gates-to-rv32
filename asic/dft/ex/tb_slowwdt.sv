// 练习 slowwdt 的测试台。每 8 个周期数一次，分频器的相位随便，所以叫的时刻允许差十几个周期
`timescale 1ns/1ps
module tb_slowwdt;
    localparam int N = 5, FULL = 8 * ((1 << N) - 1), SLACK = 16;
    logic clk = 1'b0, rst = 1'b1, kick = 1'b0, bark;
    int   quiet = 0;                       // 多少个周期没人喂了

    wdt #(.N(N)) dut (.clk(clk), .rst(rst), .kick(kick), .bark(bark));
    always #5 clk = ~clk;

    task automatic step(input logic k);
        @(negedge clk) kick = k;
        @(posedge clk) #1;
        quiet = k ? 0 : quiet + 1;
        if (quiet > SLACK && quiet < FULL - SLACK && bark !== 1'b0) begin
            $display("FAIL  slowwdt：才 %0d 个周期没人喂，bark = %b（要到 %0d 左右才该叫）", quiet, bark, FULL);
            $fatal(1, "叫早了");
        end
        if (quiet > FULL + SLACK && bark !== 1'b1) begin
            $display("FAIL  slowwdt：%0d 个周期没人喂了，还不叫", quiet);
            $fatal(1, "不叫");
        end
    endtask

    initial begin
        repeat (20) @(negedge clk);
        rst = 1'b0;
        for (int t = 0; t < 6; t++) begin
            repeat (30 + 37 * t) step(1'b0);       // 按时喂，每次隔的时间不同
            step(1'b1);
        end
        repeat (FULL + 200) step(1'b0);            // 没人喂：到点就叫，一直叫
        step(1'b1);
        repeat (SLACK + 40) step(1'b0);            // 喂了就停
        $display("PASS  slowwdt：功能没有变");
        $finish;
    end
endmodule
