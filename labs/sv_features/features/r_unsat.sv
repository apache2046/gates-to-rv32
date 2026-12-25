// @title 约束互相矛盾：randomize() 返回 0，变量保持原值
module tb;
    `include "check.svh"
    class item;
        rand bit [7:0] x;
        constraint c { x < 10; }
    endclass
    item it;
    initial begin
        it = new;
        it.x = 8'd200;
        `CHECK((it.randomize() with { x > 20; } != 0), 1'b0)
        `CHECK(it.x, 8'd200)
        `CHECK((it.randomize() != 0), 1'b1)          // 之后还能正常用
        `CHECK((it.x < 10), 1'b1)
        `DONE
    end
endmodule
