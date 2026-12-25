// 等一件事，等太久就放弃。done 永远不来，看三种写法各怎样脱身，后台的进程还活不活着
`timescale 1ns/1ps
module timeout;
    logic clk = 1'b0, done = 1'b0;
    int   beats = 0, was;
    always #5 clk = ~clk;

    // 一：一拍一拍地等，数着。不用 fork，哪里都能用
    task automatic wait_loop(input int limit);
        int n;
        n = 0;
        while (!done && n < limit) begin
            @(posedge clk);
            n++;
        end
    endtask

    // 二：两件事同时放出去，先完的那个让另一个停下。等的事和时钟无关时用
    task wait_fork(input int limit);                    // 不写 automatic，见正文
        fork begin                                      // 多包一层，下面的 disable fork 就只管里面这两个
            fork
                wait (done);
                repeat (limit) @(posedge clk);
            join_any
            disable fork;
        end join
    endtask

    // 三：少包一层
    task wait_bare(input int limit);
        fork
            wait (done);
            repeat (limit) @(posedge clk);
        join_any
        disable fork;                                   // 停掉的是“我放出去的全部进程”，包括后台那个
    endtask

    task report(input string who);                      // 接下来 10 个周期，后台数了几下
        @(negedge clk);
        was = beats;
        repeat (10) @(negedge clk);
        $display("%s  %0d ns 脱身，后台还在数：%0d", who, $time - 100, beats - was);
    endtask

    initial begin
        fork
            forever @(posedge clk) beats++;             // 后台：每个周期数一下
        join_none
        wait_loop(20);
        report("一  循环计数  ");
        wait_fork(20);
        report("二  fork 两层 ");
        wait_bare(20);
        report("三  fork 一层 ");
        $finish(0);
    end
endmodule
