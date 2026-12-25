// @title coverpoint x iff (en)：条件不成立时不计数；wildcard bins
module tb;
    `include "check.svh"
    logic [3:0] x;
    logic en = 0;
    covergroup cg;
        coverpoint x iff (en) {
            wildcard bins even = {4'b???0};
            wildcard bins odd  = {4'b???1};
        }
    endgroup
    cg c = new;
    initial begin
        x = 4; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 0)
        en = 1; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 5000)
        x = 7; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 10000)
        `DONE
    end
endmodule
