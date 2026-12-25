// @title 用 ref 传整个数组
module tb;
    `include "check.svh"
    int v [3] = '{1, 2, 3};
    int d [] = '{4, 5};
    task automatic scale(ref int a [3]);
        foreach (a[i]) a[i] *= 10;
    endtask
    function automatic int total(ref int a []);
        total = 0;
        foreach (a[i]) total += a[i];
    endfunction
    initial begin
        scale(v);
        `CHECK(v[2], 30)
        `CHECK(total(d), 9)
        `DONE
    end
endmodule
