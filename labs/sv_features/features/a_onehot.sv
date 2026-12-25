// @title $onehot、$onehot0、$countones
module tb;
    `include "check.svh"
    int n1 = 0, n01 = 0, total = 0;
    initial begin
        for (int i = 0; i < 16; i++) begin
            if ($onehot(4'(i)))  n1++;
            if ($onehot0(4'(i))) n01++;
            total += $countones(4'(i));
        end
        `CHECK(n1, 4) `CHECK(n01, 5) `CHECK(total, 32)
        `DONE
    end
endmodule
