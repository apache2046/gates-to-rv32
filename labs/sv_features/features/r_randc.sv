// @title randc：一轮之内不重复
module tb;
    `include "check.svh"
    class item;
        randc bit [2:0] x;
    endclass
    item it;
    bit [7:0] seen;
    int full = 0;
    initial begin
        it = new;
        repeat (10) begin
            seen = 0;
            repeat (8) begin
                void'(it.randomize());
                seen[it.x] = 1;
            end
            if (seen == 8'hFF) full++;               // 8 次正好把 8 个值各取一遍
        end
        `CHECK(full, 10)
        `DONE
    end
endmodule
