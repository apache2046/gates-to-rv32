// @title import pkg::*：把包里的名字搬进模块
// @kind  design
`ifndef ONLY_TB
package cfg_pkg;
    localparam int W = 8;
    typedef logic [W-1:0] word_t;
endpackage

module dut (input logic [7:0] a, output logic [7:0] y);
    import cfg_pkg::*;
    word_t t;
    assign t = ~a;
    assign y = t + 8'(W);
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] a = 8'h0F, y;
    dut u (.a(a), .y(y));
    initial begin
        #1 `CHECK(y, 8'hF8)
        `DONE
    end
endmodule
`endif
