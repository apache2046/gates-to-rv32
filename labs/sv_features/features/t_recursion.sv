// @title automatic 函数可以递归
module tb;
    `include "check.svh"
    function automatic int fib(input int k);
        if (k < 2) fib = k;
        else       fib = fib(k - 1) + fib(k - 2);
    endfunction
    initial begin
        `CHECK(fib(10), 55)
        `DONE
    end
endmodule
