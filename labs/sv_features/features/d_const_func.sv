// @title 编译时求值的函数：用函数算参数
// @kind  design
`ifndef ONLY_TB
module dut (input logic [2:0] i, output logic [15:0] y, output logic [7:0] n);
    function automatic int fact(input int k);
        fact = 1;
        for (int j = 2; j <= k; j++) fact = fact * j;
    endfunction
    localparam int F5 = fact(5);
    localparam int W  = $clog2(F5);                  // 120 需要 7 位
    logic [15:0] rom [8];
    for (genvar g = 0; g < 8; g++) begin : g_rom
        localparam int V = fact(g);
        assign rom[g] = V[15:0];
    end
    assign y = rom[i];
    assign n = 8'(W);
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [2:0] i = 5;
    logic [15:0] y;
    logic [7:0] n;
    dut u (.i(i), .y(y), .n(n));
    initial begin
        #1 `CHECK(y, 16'd120) `CHECK(n, 8'd7)
        i = 7; #1 `CHECK(y, 16'd5040)
        `DONE
    end
endmodule
`endif
