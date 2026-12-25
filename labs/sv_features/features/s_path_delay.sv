// @title specify 里的路径延迟 (a => y) = 3
// @ivflags -gspecify
module slow_buf (input logic a, output logic y);
    assign y = a;
    specify
        (a => y) = 3;
    endspecify
endmodule

module tb;
    `include "check.svh"
    logic a = 0, y;
    slow_buf u (.a(a), .y(y));
    initial begin
        #10 a = 1;
        #2 `CHECK(y, 1'b0)
        #2 `CHECK(y, 1'b1)
        `DONE
    end
endmodule
