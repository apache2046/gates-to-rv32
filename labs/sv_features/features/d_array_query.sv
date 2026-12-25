// @title 问类型的大小：$bits、$size、$left、$dimensions
// @kind  design
`ifndef ONLY_TB
module dut (output logic [7:0] bits_t, size_a, left_v, right_v, dims);
    typedef struct packed { logic [2:0] a; logic [9:0] b; } t_t;
    logic [11:4] v;
    logic [7:0]  a [5];
    assign bits_t  = 8'($bits(t_t));
    assign size_a  = 8'($size(a));
    assign left_v  = 8'($left(v));
    assign right_v = 8'($right(v));
    assign dims    = 8'($dimensions(a));
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] bits_t, size_a, left_v, right_v, dims;
    dut u (.bits_t(bits_t), .size_a(size_a), .left_v(left_v), .right_v(right_v), .dims(dims));
    initial begin
        #1 `CHECK(bits_t, 8'd13) `CHECK(size_a, 8'd5) `CHECK(left_v, 8'd11) `CHECK(right_v, 8'd4) `CHECK(dims, 8'd2)
        `DONE
    end
endmodule
`endif
