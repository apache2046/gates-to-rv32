// 第八步：fork 的几种写法。
`timescale 1ns/1ns
module tb;
    int done [3];
    int seen [$];

    task automatic work(input string name, input int len);
        #(len) $display("  %3d ns  %s 做完", $time, name);
    endtask

    initial begin
        $display("join：全做完才往下走");
        fork work("甲", 30); work("乙", 10); join
        $display("  %3d ns  往下走", $time);

        $display("join_any + disable fork：谁先完就往下走，其余停掉（看门狗就是这么写的）");
        fork
            work("正事", 500);
            begin #50 $display("  %3d ns  超时", $time); end
        join_any
        disable fork;
        $display("  %3d ns  往下走", $time);

        $display("join_none + wait fork：先放出去，过后再等齐");
        fork work("丙", 20); work("丁", 40); join_none
        $display("  %3d ns  马上往下走", $time);
        wait fork;
        $display("  %3d ns  都回来了", $time);

        // 循环里放出去的线程：每一支要有自己的变量
        for (int i = 0; i < 3; i++) begin
            automatic int k = i;
            fork begin #1 done[k] = k + 1; end join_none
        end
        wait fork;
        if ($time != 121 || done[0] != 1 || done[1] != 2 || done[2] != 3) $fatal(1, "FAIL  fork");
        $display("PASS  fork");
        $finish;
    end
endmodule
