// @title 多维打包数组 logic [3:0][7:0]，用变量选一个字节
// @kind  design
`ifndef ONLY_TB
module dut (input logic [31:0] w, input logic [1:0] i, output logic [7:0] y, output logic [31:0] rev);
    logic [3:0][7:0] lane;
    assign lane = w;
    assign y    = lane[i];
    assign rev  = {lane[0], lane[1], lane[2], lane[3]};
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] w = 32'hA1B2_C3D8, rev;
    logic [1:0]  i = 2;
    logic [7:0]  y;
    dut u (.w(w), .i(i), .y(y), .rev(rev));
    initial begin
        #1 `CHECK(y, 8'hB2) `CHECK(rev, 32'hD8C3_B2A1)
        i = 0;
        #1 `CHECK(y, 8'hD8)
        `DONE
    end
endmodule
`endif
