// @title 非打包结构体 struct：成员各放各的
// @kind  design
`ifndef ONLY_TB
module dut (input logic clk, input logic [7:0] a, output logic v, output logic [7:0] y);
    typedef struct {
        logic       valid;
        logic [7:0] data;
    } item_t;
    item_t r1, r2;
    always_ff @(posedge clk) begin
        r1.valid <= (a != 0);
        r1.data  <= a;
        r2       <= r1;                              // 整个结构体一起搬
    end
    assign v = r2.valid;
    assign y = r2.data;
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic clk = 0, v;
    logic [7:0] a = 0, y;
    dut u (.clk(clk), .a(a), .v(v), .y(y));
    initial begin
        a = 8'h21; #5 clk = 1; #5 clk = 0;
        a = 8'h00; #5 clk = 1; #5 clk = 0;
        `CHECK(v, 1'b1) `CHECK(y, 8'h21)
        #5 clk = 1; #5 clk = 0;
        `CHECK(v, 1'b0) `CHECK(y, 8'h00)
        `DONE
    end
endmodule
`endif
