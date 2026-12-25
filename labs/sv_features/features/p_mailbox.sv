// @title mailbox：两个进程之间传东西
module tb;
    `include "check.svh"
    mailbox #(int) m = new (2);                      // 最多放 2 个
    int got, sum = 0;
    time t_third;
    initial begin
        m.put(5);
        m.put(6);
        `CHECK(m.num(), 2)
        `CHECK(m.try_put(9), 0)                      // 满了，放不进
        m.put(7);                                    // 在这里等到有空位
        t_third = $time;
    end
    initial begin
        #50;
        m.peek(got); `CHECK(got, 5)                  // 看一眼，不拿走
        repeat (3) begin m.get(got); sum += got; end
        `CHECK(sum, 18)
        `CHECK(m.try_get(got), 0)
        #1 `CHECK(t_third, 64'd50)
        `DONE
    end
endmodule
