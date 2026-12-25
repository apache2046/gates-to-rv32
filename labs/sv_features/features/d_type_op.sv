// @title type(…) 运算符：声明“和它一样类型”的变量
// @kind  design
`ifndef ONLY_TB
module dut (input logic [6:0] a, output logic [7:0] y);
    logic signed [6:0] s;
    var type(s) t;                                   // 和 s 同类型：7 位，有符号
    assign s = a;
    assign t = s;
    assign y = 8'(t);                                // 有符号，所以是符号扩展
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [6:0] a = 7'h40;
    logic [7:0] y;
    dut u (.a(a), .y(y));
    initial begin
        #1 `CHECK(y, 8'hC0)
        `DONE
    end
endmodule
`endif
