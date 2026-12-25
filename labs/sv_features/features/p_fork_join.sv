// @title fork … join：几件事同时做，全做完才往下走
module tb;
    `include "check.svh"
    int order = 0;
    time t0;
    initial begin
        #100 t0 = $time;
        fork
            begin #30 order = order * 10 + 3; end
            begin #10 order = order * 10 + 1; end
            begin #20 order = order * 10 + 2; end
        join
        `CHECK(order, 123) `CHECK($time - t0, 64'd30)
        `DONE
    end
endmodule
