// @title bins b[4]：把一段取值分成固定个数的仓
module tb;
    `include "check.svh"
    int x;
    covergroup cg;
        coverpoint x { bins b [4] = {[0:9]}; }       // 10 个值分 4 份：01、23、45、6789
    endgroup
    cg c = new;
    initial begin
        x = 6; c.sample();
        x = 9; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 2500)
        x = 0; c.sample();
        x = 2; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 7500)
        `DONE
    end
endmodule
