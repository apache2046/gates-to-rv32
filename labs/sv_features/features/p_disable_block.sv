// @title disable 名字：从外面停掉另一个有名字的块
module tb;
    `include "check.svh"
    int n = 0;
    initial begin : worker
        forever #10 n++;
    end
    initial begin
        #35 disable worker;
        #100 `CHECK(n, 3)
        `DONE
    end
endmodule
