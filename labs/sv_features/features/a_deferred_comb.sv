// @title always_comb 里的 assert #0，失败时调用的函数改了别的变量
module tb;
    `include "check.svh"
    logic a = 0, b = 1;
    int   n = 0;
    function void hit(); n++; endfunction            // n 既读又写：不该让 always_comb 因为它再跑一遍
    always_comb assert #0 (a != b) else hit();
    initial begin
        #1 b = 0;
        #1 `CHECK(n, 1)
        `DONE
    end
endmodule
