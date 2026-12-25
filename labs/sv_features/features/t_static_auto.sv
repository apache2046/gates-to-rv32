// @title automatic 函数里的 static 变量：只初始化一次
module tb;
    `include "check.svh"
    int r;
    function automatic int count_auto();
        int n = 0;                                   // 每次调用都重新来
        n++;
        return n;
    endfunction
    function automatic int count_static();
        static int n = 0;                            // 只初始化一次，之后一直留着
        n++;
        return n;
    endfunction
    initial begin
        void'(count_auto());   r = count_auto();   `CHECK(r, 1)
        void'(count_static()); r = count_static(); `CHECK(r, 2)
        `DONE
    end
endmodule
