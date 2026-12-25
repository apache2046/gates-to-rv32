// @title constraint_mode 与 rand_mode：开关一条约束、一个变量
module tb;
    `include "check.svh"
    class pkt;
        rand bit [7:0] a, b;
        constraint c_small { a < 4; }
    endclass
    pkt p;
    int big = 0, moved = 0;
    initial begin
        p = new;
        p.c_small.constraint_mode(0);                // 关掉约束
        repeat (50) begin void'(p.randomize()); if (p.a >= 4) big++; end
        `CHECK((big > 0), 1'b1)
        p.c_small.constraint_mode(1);
        `CHECK(p.c_small.constraint_mode(), 1)
        big = 0;
        repeat (50) begin void'(p.randomize()); if (p.a >= 4) big++; end
        `CHECK(big, 0)
        p.b = 8'h77;
        p.b.rand_mode(0);                            // b 不再随机
        repeat (50) begin void'(p.randomize()); if (p.b != 8'h77) moved++; end
        `CHECK(moved, 0)
        `DONE
    end
endmodule
