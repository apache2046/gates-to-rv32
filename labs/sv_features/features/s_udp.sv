// @title 用真值表定义的原语 primitive … table
primitive mux2 (output y, input s, a, b);
    table
    //  s a b : y
        0 0 ? : 0;
        0 1 ? : 1;
        1 ? 0 : 0;
        1 ? 1 : 1;
    endtable
endprimitive

module tb;
    `include "check.svh"
    logic s = 0, a = 1, b = 0;
    wire  y;
    mux2 u (y, s, a, b);
    initial begin
        #1 `CHECK(y, 1'b1)
        s = 1;
        #1 `CHECK(y, 1'b0)
        b = 1;
        #1 `CHECK(y, 1'b1)
        `DONE
    end
endmodule
