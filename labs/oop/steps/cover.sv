// 第七步：covergroup。先说清“哪些情形要出现”，再一边采样一边看覆盖率。
module tb;
    int   level;
    logic push;

    covergroup cg;
        cp_level: coverpoint level {
            bins empty = {0};
            bins some  = {[1:15]};
            bins full  = {16};
        }
        cp_push: coverpoint push { bins no = {0}; bins yes = {1}; }
        both: cross cp_level, cp_push;                   // 两两组合：3 × 2 = 6 个仓
    endgroup

    cg c = new;

    task automatic see(input int l, input logic p);
        level = l;
        push  = p;
        c.sample();
        $display("采样 level=%2d push=%b  →  cp_level %5.1f%%  cp_push %5.1f%%  both %5.1f%%  合计 %5.1f%%", l, p,
                 c.cp_level.get_inst_coverage(), c.cp_push.get_inst_coverage(), c.both.get_inst_coverage(),
                 c.get_inst_coverage());
    endtask

    initial begin
        see(0, 1);
        see(1, 1);
        see(5, 1);                                       // 还是 some 那个仓：没有新东西
        see(16, 1);
        see(3, 0);
        see(0, 0);
        see(16, 0);
        if (c.get_inst_coverage() < 99.9) $fatal(1, "FAIL  cover");
        $display("PASS  cover");
        $finish;
    end
endmodule
