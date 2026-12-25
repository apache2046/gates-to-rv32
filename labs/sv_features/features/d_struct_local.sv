// @title 过程块里的局部结构体变量
// @kind  design
`ifndef ONLY_TB
module dut (input logic [15:0] x, output logic [15:0] y);
    typedef struct packed { logic [7:0] hi, lo; } pair_t;
    always_comb begin
        pair_t t;                                    // 声明在 always_comb 里面
        t    = x;
        t.lo = t.lo + 8'd1;
        y    = t;
    end
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [15:0] x = 16'h12FF, y;
    dut u (.x(x), .y(y));
    initial begin
        #1 `CHECK(y, 16'h1200)
        x = 16'hA0B0;
        #1 `CHECK(y, 16'hA0B1)
        `DONE
    end
endmodule
`endif
