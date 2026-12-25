// @title interface 数组与 interface 里的函数
// @kind  design
`ifndef ONLY_TB
interface byte_if;
    logic [7:0] d;
    function automatic logic parity();
        parity = ^d;
    endfunction
endinterface

module dut (input logic [23:0] w, output logic [2:0] p);
    byte_if b [3] ();
    for (genvar i = 0; i < 3; i++) begin : g
        assign b[i].d = w[8*i +: 8];
        assign p[i]   = b[i].parity();
    end
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [23:0] w = 24'h01_03_07;
    logic [2:0]  p;
    dut u (.w(w), .p(p));
    initial begin
        #1 `CHECK(p, 3'b101)
        `DONE
    end
endmodule
`endif
