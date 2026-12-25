// @title process 类：拿到一个进程的 handle，查状态、停掉它
module tb;
    `include "check.svh"
    process p;
    int n = 0;
    initial begin
        fork
            begin
                p = process::self();
                forever #10 n++;
            end
        join_none
        #35;
        `CHECK((p.status() == process::WAITING), 1'b1)
        p.kill();
        #50 `CHECK(n, 3)
        `CHECK((p.status() == process::KILLED), 1'b1)
        `DONE
    end
endmodule
