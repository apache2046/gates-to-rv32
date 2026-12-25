// @title cross：两个覆盖点的组合
module tb;
    `include "check.svh"
    logic push, full;
    covergroup cg;
        cp_push: coverpoint push;
        cp_full: coverpoint full;
        both:    cross cp_push, cp_full;
    endgroup
    cg c = new;
    initial begin
        {push, full} = 2'b00; c.sample();
        {push, full} = 2'b01; c.sample();
        {push, full} = 2'b10; c.sample();
        // 两个单项都是 100%，组合只有 3/4：平均 (100 + 100 + 75) / 3
        `CHECK(int'(c.get_inst_coverage() * 100), 9167)
        {push, full} = 2'b11; c.sample();
        `CHECK(int'(c.get_inst_coverage() * 100), 10000)
        `DONE
    end
endmodule
