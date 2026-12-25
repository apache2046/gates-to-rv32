// @title always_comb 对函数体里读到的信号也敏感
// @kind  design
`ifndef ONLY_TB
module dut (input logic [7:0] a, b, output logic [7:0] y);
    function automatic logic [7:0] add_b(input logic [7:0] x);
        add_b = x + b;                               // b 不是参数，是从模块里直接读的
    endfunction
    always_comb y = add_b(a);
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] a = 8'd1, b = 8'd1, y;
    dut u (.a(a), .b(b), .y(y));
    initial begin
        #1 `CHECK(y, 8'd2)
        b = 8'd50;                                   // 只改 b
        #1 `CHECK(y, 8'd51)
        `DONE
    end
endmodule
`endif
