// 练习 rules3 的测试台：一个会算 1 – 8 个周期的部件。+mode=0 守规矩，1 – 3 各破一条
`timescale 1ns/1ps
module tb_rules3;
    logic clk = 1'b0, rst = 1'b1, start = 1'b0, busy = 1'b0, done = 1'b0;
    int   mode = 0;

    rules3 chk (.*);

    always #5 clk = ~clk;

    // 启动一次：过 lat 个周期 done 亮一下
    task automatic run(input int lat);
        @(negedge clk) start = 1'b1; done = 1'b0;
        for (int k = 1; k <= lat; k++) begin
            @(negedge clk);
            start = (mode == 2 && lat == 5 && k == 3);          // 还在算就又来一个 start
            done  = (k == lat);
            busy  = (k != lat);
        end
        @(negedge clk) start = 1'b0; busy = 1'b0;
        done = (mode == 1 && lat == 4);                         // done 多亮了一个周期
    endtask

    // 接连两次：done 亮着的那个周期 busy 已经放下，可以当场启动下一次。start 和上一次的 done 在同一个周期
    task automatic back_to_back(input int first, input int second);
        @(negedge clk) start = 1'b1; done = 1'b0;
        for (int k = 1; k <= first + second; k++) begin
            @(negedge clk);
            start = (k == first);
            done  = (k == first || k == first + second);
            busy  = !done;
        end
        @(negedge clk) done = 1'b0; busy = 1'b0;
    endtask

    initial begin
        void'($value$plusargs("mode=%d", mode));
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int lat = 1; lat <= 8; lat++) run(lat);
        back_to_back(3, mode == 3 ? 9 : 8);                     // mode 3：第二次慢了一个周期
        @(negedge clk) done = 1'b0;
        repeat (12) @(negedge clk);
        $display("END");
        $finish;
    end
endmodule
