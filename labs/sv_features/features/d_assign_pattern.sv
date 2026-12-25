// @title 赋值模式 '{…}：按名字、按次序、default
// @kind  design
`ifndef ONLY_TB
module dut (input logic [1:0] i, output logic [7:0] y, output logic [11:0] s);
    typedef struct packed { logic [3:0] a, b, c; } abc_t;
    localparam abc_t K = '{c: 4'h3, a: 4'h1, default: 4'hF};
    logic [7:0] t [4];
    assign t = '{8'h10, 8'h20, 8'h30, 8'h40};
    assign y = t[i];
    assign s = K;
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [1:0] i = 0;
    logic [7:0] y;
    logic [11:0] s;
    dut u (.i(i), .y(y), .s(s));
    initial begin
        #1 `CHECK(y, 8'h10) `CHECK(s, 12'h1F3)
        i = 3; #1 `CHECK(y, 8'h40)
        `DONE
    end
endmodule
`endif
