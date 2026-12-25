// @title 端口简写：.clk 和 .*
// @kind  design
`ifndef ONLY_TB
module addk (input logic [7:0] a, k, output logic [7:0] y);
    assign y = a + k;
endmodule

module dut (input logic [7:0] a, k, output logic [7:0] y1, y2);
    logic [7:0] y;
    addk u0 (.a, .k, .y(y1));                        // 同名的端口只写名字
    addk u1 (.*);                                    // 同名的全部自动接上
    assign y2 = y;
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] a = 8'd10, k = 8'd100, y1, y2;
    dut u (.a(a), .k(k), .y1(y1), .y2(y2));
    initial begin
        #1 `CHECK(y1, 8'd110) `CHECK(y2, 8'd110)
        `DONE
    end
endmodule
`endif
