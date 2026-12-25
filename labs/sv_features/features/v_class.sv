// @title 类里的 covergroup：在 new 里建，方法里采样
module tb;
    `include "check.svh"
    class cov;
        logic [1:0] kind;
        covergroup cg;
            coverpoint kind;
        endgroup
        function new();
            cg = new;
        endfunction
        function void write(logic [1:0] k);
            kind = k;
            cg.sample();
        endfunction
        function int pct();
            return int'(cg.get_inst_coverage());
        endfunction
    endclass
    cov c;
    initial begin
        c = new;
        c.write(0); c.write(3); c.write(3);
        `CHECK(c.pct(), 50)
        `DONE
    end
endmodule
