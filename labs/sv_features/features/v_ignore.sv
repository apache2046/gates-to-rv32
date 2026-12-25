// @title ignore_bins：不计入分母的取值
module tb;
    `include "check.svh"
    logic [1:0] x;
    covergroup cg;
        coverpoint x {
            bins        v [] = {[0:3]};
            ignore_bins no   = {3};
        }
    endgroup
    cg c = new;
    initial begin
        x = 0; c.sample();
        x = 1; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 6667)      // 3 个里的 2 个
        x = 3; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 6667)
        x = 2; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 10000)
        `DONE
    end
endmodule
