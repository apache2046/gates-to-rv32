// @title std::randomize：不写类，直接随机几个变量
module tb;
    `include "check.svh"
    int a, b, bad = 0;
    bit [7:0] seen = 0;
    initial begin
        repeat (100) begin
            if (!std::randomize(a, b) with { a inside {[1:6]}; b inside {[1:6]}; a + b == 9; }) bad++;
            if (a + b != 9 || a < 1 || a > 6 || b < 1 || b > 6) bad++;
            seen[a[2:0]] = 1'b1;
        end
        `CHECK(bad, 0) `CHECK(seen, 8'b0111_1000)    // a 只能是 3、4、5、6，四种都见过
        `DONE
    end
endmodule
