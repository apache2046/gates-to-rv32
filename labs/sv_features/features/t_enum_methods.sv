// @title 枚举的方法：name、next、prev、first、last、num
module tb;
    `include "check.svh"
    typedef enum logic [2:0] {RED = 1, GREEN = 3, BLUE = 4} color_t;
    color_t c;
    int n = 0, total = 0;
    initial begin
        c = GREEN;
        `CHECKS(c.name(), "GREEN")
        `CHECK(c.num(), 3)
        `CHECK(c.next(), 3'd4) `CHECK(c.prev(), 3'd1)
        c = c.last();
        `CHECK(c.next(), 3'd1)                       // 从最后一个绕回第一个
        c = c.first();
        do begin
            n++;
            total += int'(c);
            c = c.next();
        end while (c != c.first());
        `CHECK(n, 3) `CHECK(total, 8)
        `DONE
    end
endmodule
