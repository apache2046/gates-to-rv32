// 练习 cover 的参考答案
package cover_pkg;
    class arb_cov;
        bit [1:0] req, gnt;

        covergroup cg;
            cp_req: coverpoint req;
            cp_win: coverpoint gnt iff (req == 2'b11) {
                bins w0 = {2'b01};
                bins w1 = {2'b10};
            }
            cp_turn: coverpoint gnt {
                bins to1 = (2'b01 => 2'b10);
                bins to0 = (2'b10 => 2'b01);
            }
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
