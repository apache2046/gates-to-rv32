// @title 任务的参数：ref、默认值、按名字传
module tb;
    `include "check.svh"
    int v = 3, r;
    task automatic scale(ref int a, input int by = 10);
        a = a * by;                                  // ref：改的就是外面那个变量
    endtask
    function automatic int sub(input int a = 0, input int b = 0);
        return a - b;
    endfunction
    initial begin
        scale(v);
        `CHECK(v, 30)
        scale(v, 2);
        `CHECK(v, 60)
        r = sub(.b(1), .a(5));
        `CHECK(r, 4)
        r = sub(.b(3));
        `CHECK(r, -3)
        `DONE
    end
endmodule
