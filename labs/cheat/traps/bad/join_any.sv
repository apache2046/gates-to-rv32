// 工具：Icarus
// 现象：崩溃
// 说明：`automatic` 的任务里用 `join_any` 或 `join_none`
// 改法：模块里的任务去掉 `automatic`；或者用循环计数，不用 `fork`
module t;
    task automatic wait_two(input int a, b);
        fork
            #(a);
            #(b);
        join_any
        disable fork;
    endtask
    initial begin
        wait_two(10, 30);
        if ($time == 10) $display("PASS");
    end
endmodule
