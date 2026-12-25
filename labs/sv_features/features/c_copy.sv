// @title 浅拷贝 new 对象：里面的 handle 照抄，对象不复制
module tb;
    `include "check.svh"
    class inner; int v = 1; endclass
    class outer;
        int   n = 1;
        inner i = new;
        function outer deep();
            deep   = new this;                       // 先浅拷贝
            deep.i = new this.i;                     // 再把里面的也复制一份
        endfunction
    endclass
    outer a, b, c;
    initial begin
        a = new;
        b = new a;
        c = a.deep();
        a.n = 7; a.i.v = 7;
        `CHECK(b.n, 1) `CHECK(b.i.v, 7)              // n 是各自的，i 是共用的
        `CHECK(c.n, 1) `CHECK(c.i.v, 1)
        `DONE
    end
endmodule
