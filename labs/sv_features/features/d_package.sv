// @title package：用 pkg::名字 引用
// @kind  design
`ifndef ONLY_TB
package math_pkg;
    localparam int W = 8;
    typedef enum logic [1:0] {ADD, SUB, AND, OR} op_t;
    function automatic logic [W-1:0] double(input logic [W-1:0] x);
        double = x << 1;
    endfunction
endpackage

module dut (input logic [1:0] op, input logic [math_pkg::W-1:0] a, b, output logic [math_pkg::W-1:0] y);
    always_comb
        case (op)
            math_pkg::ADD: y = a + b;
            math_pkg::SUB: y = a - b;
            math_pkg::AND: y = a & b;
            default:       y = math_pkg::double(a | b);
        endcase
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [1:0] op = 0;
    logic [7:0] a = 8'h0C, b = 8'h05, y;
    dut u (.op(op), .a(a), .b(b), .y(y));
    initial begin
        #1 `CHECK(y, 8'h11)
        op = 1; #1 `CHECK(y, 8'h07)
        op = 2; #1 `CHECK(y, 8'h04)
        op = 3; #1 `CHECK(y, 8'h1A)
        `DONE
    end
endmodule
`endif
