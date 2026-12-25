// @title 类型覆盖率 get_coverage()：几个实例怎么合起来
module tb;
    `include "check.svh"
    covergroup cg with function sample(logic [1:0] x);
        coverpoint x;
    endgroup
    cg a = new, b = new;
    initial begin
        a.sample(0);
        b.sample(1); b.sample(2);
        `CHECK(int'(a.get_inst_coverage() * 100), 2500)
        `CHECK(int'(b.get_inst_coverage() * 100), 5000)
        `CHECK(int'(cg::get_coverage() * 100), 3750)         // 默认是各实例的平均，不是并集
        `DONE
    end
endmodule
