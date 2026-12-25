// fork 的三种收法：同样两件事，A 要 10 ns，B 要 30 ns，后面那一句几时执行
`timescale 1ns/1ps
module show_fork;
    int t0;
    int a_end, b_end;
    task automatic job(input int t, ref int stamp);
        #(t);
        stamp = int'($time) - t0;
    endtask
    task automatic start();
        t0    = int'($time);
        a_end = -1;
        b_end = -1;
    endtask
    function automatic string at(input int t);
        at = (t < 0) ? "没做完" : $sformatf("%0d ns", t);
    endfunction
    `define ROW(what, why) $display("%s\t%0d ns\t%s\t%s\t%s", what, now, at(a_end), at(b_end), why);

    int now;
    initial begin
        start();
        fork
            job(10, a_end);
            job(30, b_end);
        join
        now = int'($time) - t0;
        #50 `ROW("fork … join", "等全部做完")

        start();
        fork
            job(10, a_end);
            job(30, b_end);
        join_any
        now = int'($time) - t0;
        #50 `ROW("fork … join_any", "做完一个就往下走，另一个在背后接着做")

        start();
        fork
            job(10, a_end);
            job(30, b_end);
        join_any
        disable fork;
        now = int'($time) - t0;
        #50 `ROW("fork … join_any  disable fork;", "做完一个就往下走，另一个停掉：超时就是这样写的")

        start();
        fork
            job(10, a_end);
            job(30, b_end);
        join_none
        now = int'($time) - t0;
        #50 `ROW("fork … join_none", "放出去就不管了")

        start();
        fork
            job(10, a_end);
            job(30, b_end);
        join_none
        wait fork;
        now = int'($time) - t0;
        #50 `ROW("fork … join_none  wait fork;", "先放出去，要收的时候再等齐")
        $finish(0);
    end
endmodule
