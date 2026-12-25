// @title covergroup：手写的 bins，sample()，get_inst_coverage()
module tb;
    `include "check.svh"
    logic [3:0] x;
    covergroup cg;
        cp: coverpoint x {
            bins zero   = {0};
            bins low    = {[1:3]};
            bins high[] = {[12:15]};                 // 每个值一个仓：4 个
        }
    endgroup
    cg c = new;
    initial begin
        `CHECK(int'(c.get_inst_coverage() * 100), 0)
        x = 0;  c.sample();
        x = 2;  c.sample();
        x = 3;  c.sample();                          // 还是 low 那个仓
        x = 7;  c.sample();                          // 不属于任何仓
        x = 12; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 5000)      // 6 个仓里碰到 3 个
        `DONE
    end
endmodule
