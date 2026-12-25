// @title 所有合法的组合机会均等（不加 solve … before 时）
module tb;
    `include "check.svh"
    class item;
        rand bit       flag;
        rand bit [3:0] d;
        constraint c { flag -> d == 0; }             // 17 种合法组合：flag=0 有 16 种，flag=1 只有 1 种
    endclass
    item it;
    int n = 0;
    initial begin
        it = new;
        repeat (850) begin
            void'(it.randomize());
            if (it.flag) n++;
        end
        `CHECK((n > 20 && n < 85), 1'b1)             // 期望 850/17 = 50，标准差约 7
        `DONE
    end
endmodule
