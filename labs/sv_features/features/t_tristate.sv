// @title 三态总线：两个驱动、松手、上拉
module pad (inout wire io, input logic oe, d, output logic in);
    assign io = oe ? d : 1'bz;
    assign in = io;
endmodule

module tb;
    `include "check.svh"
    wire  bus;
    logic oe1 = 0, oe2 = 0, d1 = 0, d2 = 0, in1, in2;
    pullup (bus);                                    // 没人驱动时是 1
    pad p1 (.io(bus), .oe(oe1), .d(d1), .in(in1));
    pad p2 (.io(bus), .oe(oe2), .d(d2), .in(in2));
    initial begin
        #1 `CHECK(in1, 1'b1)
        oe1 = 1; d1 = 0;
        #1 `CHECK(in2, 1'b0)
        oe1 = 0; oe2 = 1; d2 = 1;
        #1 `CHECK(in1, 1'b1)
        d2 = 0;
        #1 `CHECK(in1, 1'b0)
        oe2 = 0;
        #1 `CHECK(in1, 1'b1)
        `DONE
    end
endmodule
