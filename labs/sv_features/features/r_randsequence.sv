// @title randsequence：按文法产生一串动作
module tb;
    `include "check.svh"
    int log [$];
    int reads = 0, writes = 0;
    initial begin
        repeat (200)
            randsequence (main)
                main  : start body stop;
                start : { log.push_back(1); };
                body  : read := 1 | write := 3;
                read  : { reads++;  log.push_back(2); };
                write : { writes++; log.push_back(2); };
                stop  : { log.push_back(3); };
            endsequence
        `CHECK(log.size(), 600)
        `CHECK(log[0], 1) `CHECK(log[1], 2) `CHECK(log[2], 3)
        `CHECK((reads > 25 && reads < 80), 1'b1)     // 期望 50
        `CHECK(reads + writes, 200)
        `DONE
    end
endmodule
