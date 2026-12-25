// @title 推迟的立即断言 assert #0：不理会同一时刻里的毛刺
module tb;
    `include "check.svh"
    logic a = 0, b;
    int   n = 0;
    function void hit(); n++; endfunction            // 推迟的断言，后面只许写一个子程序调用
    assign b = ~a;                                   // 正确时 a 和 b 永远相反，但 b 总是晚一点点才变
    always @(a, b) assert #0 (a != b) else hit();
    initial begin
        #1 a = 1;
        #1 a = 0;
        #1 `CHECK(n, 0)                              // 瞬间的不一致不算
        force b = 1'b0;                              // 真的错了：两个都是 0
        #1 `CHECK(n, 1)
        `DONE
    end
endmodule
