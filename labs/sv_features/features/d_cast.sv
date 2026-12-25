// @title 类型转换：8'(x)、signed'(x)、type_t'(x)
// @kind  design
`ifndef ONLY_TB
module dut (input logic [7:0] a, b, output logic lt_s, output logic [15:0] sx, output logic [3:0] lo, output logic [1:0] st);
    typedef enum logic [1:0] {IDLE, BUSY, DONE} st_t;
    st_t s;
    assign lt_s = signed'(a) < signed'(b);           // 当成有符号数比较
    assign sx   = 16'(signed'(a));                   // 先当有符号，再扩到 16 位：符号扩展
    assign lo   = 4'(a);                             // 截断
    assign s    = st_t'(a[1:0]);
    assign st   = s;
endmodule
`endif

`ifndef ONLY_DUT
module tb;
    `include "check.svh"
    logic [7:0] a = 8'hF2, b = 8'h01;
    logic lt_s;
    logic [15:0] sx;
    logic [3:0] lo;
    logic [1:0] st;
    dut u (.a(a), .b(b), .lt_s(lt_s), .sx(sx), .lo(lo), .st(st));
    initial begin
        #1 `CHECK(lt_s, 1'b1) `CHECK(sx, 16'hFFF2) `CHECK(lo, 4'h2) `CHECK(st, 2'd2)
        `DONE
    end
endmodule
`endif
