// @title 四态值 x 和 z：没初始化的寄存器、=== 与 ==
module tb;
    `include "check.svh"
    logic       r;                                   // 没有初始化
    logic [3:0] v = 4'b10xz;
    logic       took_else = 0;
    initial begin
        `CHECK((r === 1'bx), 1'b1)
        `CHECK((v == 4'b10xz), 1'bx)                 // == 遇到 x 得 x
        `CHECK((v === 4'b10xz), 1'b1)
        `CHECK((1'b0 & 1'bx), 1'b0) `CHECK((1'b1 & 1'bx), 1'bx)
        if (r) took_else = 0; else took_else = 1;    // x 当成“不成立”
        `CHECK(took_else, 1'b1)
        `CHECK($isunknown(v), 1'b1)
        `DONE
    end
endmodule
