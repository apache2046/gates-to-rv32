// @title 交叉覆盖里挑组合：binsof … intersect、ignore_bins
module tb;
    `include "check.svh"
    logic [1:0] a, b;
    covergroup cg;
        ca: coverpoint a;
        cb: coverpoint b;
        ab: cross ca, cb {
            ignore_bins same = binsof(ca) intersect {0} && binsof(cb) intersect {0};    // 去掉 (0,0)
            option.weight = 1;
        }
        option.per_instance = 1;
    endgroup
    cg c = new;
    initial begin
        for (int i = 0; i < 4; i++)
            for (int j = 0; j < 4; j++) begin
                a = 2'(i); b = 2'(j);
                if (!(i == 0 && j == 0)) c.sample();
            end
        `CHECK(int'(c.get_inst_coverage() * 100), 10000)     // 剩下 15 个都到了
        `DONE
    end
endmodule
