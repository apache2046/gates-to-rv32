// @title 多维打包数组：变量下标后面再选一位 lane[i][3]
// @kind  design
`ifndef ONLY_TB
module dut (input logic [31:0] w, input logic [1:0] i, output logic b);
    logic [3:0][7:0] lane;
    assign lane = w;
    assign b    = lane[i][3];
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] w = 32'hA1B2_C3D8;
    logic [1:0]  i = 2;
    logic        b;
    dut u (.w(w), .i(i), .b(b));
    initial begin
        #1 `CHECK(b, 1'b0)
        i = 0;
        #1 `CHECK(b, 1'b1)
        `DONE
    end
endmodule
`endif
