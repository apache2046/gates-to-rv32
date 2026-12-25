// @title solve … before：先定谁，改变的是概率
module tb;
    `include "check.svh"
    class item;
        rand bit       flag;
        rand bit [3:0] d;
        constraint c { flag -> d == 0; solve flag before d; }
    endclass
    item it;
    int n = 0, bad = 0;
    initial begin
        it = new;
        repeat (850) begin
            void'(it.randomize());
            if (it.flag) n++;
            if (it.flag && it.d != 0) bad++;
        end
        `CHECK(bad, 0)
        `CHECK((n > 350 && n < 500), 1'b1)           // 先掷 flag：一半一半，期望 425
        `DONE
    end
endmodule
