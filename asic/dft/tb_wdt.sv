// wdt 的功能测试。同一份测试台测三样东西：RTL、综合出来的网表、插了 scan chain 的网表。
//   -DSCAN 时被测的是插了 scan chain 的网表：多出来的三个引脚接成“正常工作”的样子
`timescale 1ns/1ps
module tb_wdt;
    localparam int N    = 8;                    // 用 8 位的版本：255 个周期就能等到它叫
    localparam int FULL = (1 << N) - 1;

    logic clk = 1'b0, rst = 1'b1, kick = 1'b0, bark;
    int   quiet;                                // 参考模型：已经多少个周期没人喂了

`ifdef SCAN
    logic scan_out;
    wdt dut (.clk(clk), .rst(rst), .kick(kick), .bark(bark),
             .scan_en(1'b0), .scan_in(1'b0), .scan_out(scan_out));
`elsif GATES
    wdt dut (.clk(clk), .rst(rst), .kick(kick), .bark(bark));
`else
    wdt #(.N(N)) dut (.clk(clk), .rst(rst), .kick(kick), .bark(bark));
`endif

    always #5 clk = ~clk;

    // 走一个周期：下降沿改输入，上升沿之后 1 ns 检查
    task automatic step(input logic r, input logic k);
        @(negedge clk);
        rst = r; kick = k;
        @(posedge clk);
        if (r || k)            quiet = 0;
        else if (quiet < FULL) quiet = quiet + 1;
        #1;
        if (bark !== (quiet == FULL)) begin
            $display("FAIL  wdt：%0t ns，已经 %0d 个周期没人喂，bark=%b，应当是 %b",
                     $time, quiet, bark, quiet == FULL);
            $fatal(1, "wdt 的行为不对");
        end
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        if (!$test$plusargs("nodump")) begin
            $dumpfile("build/wdt.vcd");
            $dumpvars(0, tb_wdt);
        end
        repeat (2) step(1'b1, 1'b0);
        repeat (100) step(1'b0, 1'b0);          // 按时喂：不该叫
        step(1'b0, 1'b1);
        repeat (FULL - 1) step(1'b0, 1'b0);     // 差一个周期就到头，也不该叫
        step(1'b0, 1'b1);
        repeat (FULL + 20) step(1'b0, 1'b0);    // 没人喂：到点必须叫，而且一直叫
        step(1'b0, 1'b1);                       // 喂一次就安静
        repeat (5) step(1'b0, 1'b0);
        $display("PASS  wdt：按时喂不叫，没人喂在第 %0d 个周期叫，喂了就停", FULL);
        $finish;
    end
endmodule
