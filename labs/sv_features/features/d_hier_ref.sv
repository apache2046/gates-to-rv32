// @title 直接引用子模块里面的信号：u.half
// @kind  design
`ifndef ONLY_TB
module leaf (input logic [7:0] x, output logic [7:0] y);
    logic [7:0] half;
    assign half = x >> 1;
    assign y    = half + 8'd1;
endmodule

module dut (input logic [7:0] x, output logic [7:0] y, output logic [7:0] peek);
    leaf u (.x(x), .y(y));
    assign peek = u.half;                            // 没有从端口引出来
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] x = 8'd100, y, peek;
    dut u (.x(x), .y(y), .peek(peek));
    initial begin
        #1 `CHECK(y, 8'd51) `CHECK(peek, 8'd50)
        x = 8'd7;
        #1 `CHECK(y, 8'd4) `CHECK(peek, 8'd3)
        `DONE
    end
endmodule
`endif
