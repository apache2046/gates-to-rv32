// stopwatch 的测试台：自己另外记着“走了多少个周期”，用除法和取余算出该显示什么，每个周期都比。
// DIV 和 MS 都改小了：4 个周期算 1 毫秒，10 毫秒算 1 秒，走满 60 分钟只要 144000 个周期
`timescale 1ns/1ps
module tb_stopwatch;
    localparam int DIV = 4, MS = 10;

    logic       clk = 1'b0;
    logic       rst, run;
    logic [3:0] ms;
    logic [5:0] sec, min;

    stopwatch #(.DIV(DIV), .MS(MS)) dut (.clk(clk), .rst(rst), .run(run), .ms(ms), .sec(sec), .min(min));

    always #5 clk = ~clk;

    int ran = 0;                                    // run 为 1 的周期数
    task automatic step();
        int t;
        @(posedge clk); #1;
        if (run) ran++;
        t = ran / DIV;                              // 走了多少“毫秒”
        if (int'(ms) != t % MS || int'(sec) != t / MS % 60 || int'(min) != t / MS / 60 % 60) begin
            $display("FAIL  stopwatch：走了 %0d 个周期，显示 %0d:%02d.%0d，应当是 %0d:%02d.%0d",
                     ran, min, sec, ms, t / MS / 60 % 60, t / MS % 60, t % MS);
            $fatal(1, "秒表走得不对");
        end
    endtask

    initial begin
        rst = 1'b1; run = 1'b0;
        @(posedge clk); #1;
        @(negedge clk); rst = 1'b0; run = 1'b1;
        repeat (2350) step();
        @(negedge clk); run = 1'b0;                 // 停一会儿：显示不许动
        repeat (9) step();
        @(negedge clk); run = 1'b1;
        $dumpfile("build/stopwatch.vcd");           // 只录 59 秒 → 1 分附近的一小段
        $dumpvars(0, tb_stopwatch);
        repeat (120) step();
        $dumpoff;
        repeat (142000) step();
        $display("走了 %0d 个周期，显示 %0d:%02d.%0d", ran, min, sec, ms);
        $display("PASS  stopwatch：每个周期都和用除法算出来的时间一致");
        $finish;
    end
endmodule
