// @title randcase：按权重挑一个分支
module tb;
    `include "check.svh"
    int n [3] = '{0, 0, 0};
    initial begin
        repeat (1000)
            randcase
                1: n[0]++;
                3: n[1]++;
                0: n[2]++;                           // 权重 0：永远不选
            endcase
        `CHECK(n[2], 0)
        `CHECK((n[0] > 180 && n[0] < 320), 1'b1)     // 期望 250
        `CHECK((n[0] + n[1]), 1000)
        `DONE
    end
endmodule
