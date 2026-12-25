// 练习 cover：给一个两路仲裁器写功能覆盖。
// req[0]、req[1] 是两路请求，gnt 是仲裁结果（01、10，没人要时是 00）。每个周期 sample 一次。要覆盖：
//   cp_req   req 的四种取值，各一个仓
//   cp_win   两路同时请求（req 为 11）时谁赢了：gnt 为 01、为 10，两个仓。不是同时请求的周期不算
//   cp_turn  轮换：相邻两次采样，gnt 从 01 变成 10，和从 10 变成 01，两个仓
// 覆盖率就是这三个覆盖点的平均，用 cg.get_inst_coverage() 得到。
package cover_pkg;
    class arb_cov;
        bit [1:0] req, gnt;

        covergroup cg;
            cp_req: coverpoint req;              // 这一个已经写好了；还差两个
        endgroup

        function new();
            cg = new;
        endfunction

        function void sample(bit [1:0] req, gnt);
            this.req = req;
            this.gnt = gnt;
            cg.sample();
        endfunction

        function real pct();
            return cg.get_inst_coverage();
        endfunction
    endclass
endpackage
