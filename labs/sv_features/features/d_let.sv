// @title let：带名字的表达式
// @kind  design
`ifndef ONLY_TB
module dut (input logic [7:0] a, b, output logic [7:0] y, output logic same);
    let max2(x, z)  = (x > z) ? x : z;
    let equal(x, z) = (x == z);
    assign y    = max2(a, b);
    assign same = equal(a, b);
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] a = 8'd9, b = 8'd200, y;
    logic same;
    dut u (.a(a), .b(b), .y(y), .same(same));
    initial begin
        #1 `CHECK(y, 8'd200) `CHECK(same, 1'b0)
        b = 8'd9;
        #1 `CHECK(y, 8'd9) `CHECK(same, 1'b1)
        `DONE
    end
endmodule
`endif
