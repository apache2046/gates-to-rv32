// @title with function sample(…)：采样时把值当参数传进来
module tb;
    `include "check.svh"
    covergroup cg with function sample(int level, bit push);
        lv: coverpoint level { bins empty = {0}; bins mid = {[1:3]}; bins full = {4}; }
        pu: coverpoint push;
    endgroup
    cg c = new;
    initial begin
        c.sample(0, 1);
        c.sample(4, 1);
        // 2/3 与 1/2 的平均：58.33
        `CHECK(int'(c.get_inst_coverage() * 100), 5833)
        `DONE
    end
endmodule
