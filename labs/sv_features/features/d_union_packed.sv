// @title 打包联合体 union packed：同一串位的两种看法
// @kind  design
`ifndef ONLY_TB
module dut (input logic [31:0] w, output logic [7:0] b0, b3, output logic [31:0] y);
    typedef union packed {
        logic [31:0]     word;
        logic [3:0][7:0] bytes;
    } view_t;
    view_t u, t;
    assign u  = w;
    assign b0 = u.bytes[0];
    assign b3 = u.bytes[3];
    always_comb begin
        t.word     = w;
        t.bytes[1] = 8'hFF;                          // 通过“字节”那一面改，从“字”那一面读
        y          = t.word;
    end
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [31:0] w = 32'h1234_5678, y;
    logic [7:0]  b0, b3;
    dut u (.w(w), .b0(b0), .b3(b3), .y(y));
    initial begin
        #1 `CHECK(b0, 8'h78) `CHECK(b3, 8'h12) `CHECK(y, 32'h1234_FF78)
        `DONE
    end
endmodule
`endif
