// @title option.at_least：至少碰到几次才算
module tb;
    `include "check.svh"
    bit x;
    covergroup cg;
        option.at_least = 3;
        coverpoint x;
    endgroup
    cg c = new;
    initial begin
        x = 0; repeat (3) c.sample();
        x = 1; repeat (2) c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 5000)
        c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 10000)
        `DONE
    end
endmodule
