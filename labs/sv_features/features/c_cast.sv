// @title $cast：从父类的 handle 转回子类的 handle
module tb;
    `include "check.svh"
    class base; endclass
    class a_t extends base; int v = 5; endclass
    class b_t extends base; int w = 6; endclass
    base h;
    a_t  a, a2;
    b_t  b;
    initial begin
        a = new;
        h = a;                                       // 往上转：不用写什么
        `CHECK(($cast(a2, h) != 0), 1'b1)            // 往下转：真的是 a_t 才成功
        `CHECK(a2.v, 5)
        `CHECK(($cast(b, h) != 0), 1'b0)             // 不是 b_t：返回 0
        `CHECK((b == null), 1'b1)
        `DONE
    end
endmodule
