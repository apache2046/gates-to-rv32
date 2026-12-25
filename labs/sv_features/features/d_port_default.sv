// @title 输入端口的默认值 input … k = 3
// @kind  design
`ifndef ONLY_TB
module addk (input logic [7:0] a, input logic [7:0] k = 8'd3, output logic [7:0] y);
    assign y = a + k;
endmodule

module dut (input logic [7:0] a, k, output logic [7:0] y1, y2);
    addk u1 (.a(a), .y(y1));                         // k 不接：用默认值
    addk u2 (.a(a), .k(k), .y(y2));                  // k 接了：默认值不起作用
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] a, k, y1, y2;
    dut u (.a(a), .k(k), .y1(y1), .y2(y2));
    initial begin
        a = 8'd10;
        k = 8'd100;
        #1 `CHECK(y1, 8'd13) `CHECK(y2, 8'd110)
        `DONE
    end
endmodule
`endif
