// @title 跳变覆盖 (0 => 1 => 2)
module tb;
    `include "check.svh"
    int x;
    covergroup cg;
        coverpoint x {
            bins up   = (0 => 1 => 2);
            bins down = (2 => 0), (1 => 0);          // 两种走法合成一个仓
        }
    endgroup
    cg c = new;
    task automatic go(input int v);
        x = v;
        c.sample();
    endtask
    initial begin
        go(0); go(1); go(1); go(2);                  // 中间多停一次，不算
        `CHECK(int'(c.get_inst_coverage() * 100), 0)
        go(0);
        `CHECK(int'(c.get_inst_coverage() * 100), 5000)
        go(1); go(2);
        `CHECK(int'(c.get_inst_coverage() * 100), 10000)
        `DONE
    end
endmodule
