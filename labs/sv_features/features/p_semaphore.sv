// @title semaphore：一把钥匙，同一时刻只让一个进程进去
module tb;
    `include "check.svh"
    semaphore key = new (1);
    int inside_now = 0, worst = 0, done = 0;
    task automatic work(input int len);
        key.get(1);
        inside_now++;
        if (inside_now > worst) worst = inside_now;
        #(len);
        inside_now--;
        key.put(1);
        done++;
    endtask
    initial begin
        fork
            work(10);
            work(20);
            work(5);
        join
        `CHECK(worst, 1) `CHECK(done, 3) `CHECK($time, 64'd35)
        `CHECK(key.try_get(2), 0)
        `DONE
    end
endmodule
