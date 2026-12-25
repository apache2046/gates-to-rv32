// @title dist：给取值分配权重（:= 每个值，:/ 整段平分）
module tb;
    `include "check.svh"
    class item;
        rand bit [7:0] x;
        constraint c { x dist { 0 := 40, [1:4] :/ 40, [10:13] := 5 }; }
    endclass
    item it;
    int n0 = 0, n1 = 0, n2 = 0, other = 0;
    initial begin
        it = new;
        repeat (1000) begin
            void'(it.randomize());
            if (it.x == 0) n0++;
            else if (it.x <= 4) n1++;
            else if (it.x >= 10 && it.x <= 13) n2++;
            else other++;
        end
        `CHECK(other, 0)                             // 期望 400、400、200
        `CHECK((n0 > 320 && n0 < 480), 1'b1)
        `CHECK((n1 > 320 && n1 < 480), 1'b1)
        `CHECK((n2 > 140 && n2 < 260), 1'b1)
        `DONE
    end
endmodule
