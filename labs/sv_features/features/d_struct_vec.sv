// @title 打包的结构体数组 pair_t [3:0] m：m[i].lo
// @kind  design
`ifndef ONLY_TB
module dut (input logic [63:0] x, input logic [1:0] i, output logic [7:0] lo, output logic [15:0] all);
    typedef struct packed { logic [7:0] hi, lo; } pair_t;
    pair_t [3:0] m;
    assign m   = x;
    assign lo  = m[i].lo;
    assign all = m[i];
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [63:0] x = 64'hA1B2_C3D4_E5F6_0718;
    logic [1:0]  i = 2'd2;
    logic [7:0]  lo;
    logic [15:0] all;
    dut u (.x(x), .i(i), .lo(lo), .all(all));
    initial begin
        #1 `CHECK(lo, 8'hD4) `CHECK(all, 16'hC3D4)
        i = 2'd0;
        #1 `CHECK(lo, 8'h18) `CHECK(all, 16'h0718)
        i = 2'd3;
        #1 `CHECK(lo, 8'hB2) `CHECK(all, 16'hA1B2)
        `DONE
    end
endmodule
`endif
