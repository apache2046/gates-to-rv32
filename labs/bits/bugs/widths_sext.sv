// 同样的 a 和 b，十种写法
`timescale 1ns/1ps
module widths (
    input  logic [3:0] a,
    input  logic [3:0] b,
    output logic [3:0] sum4,
    output logic [4:0] sum5,
    output logic [3:0] avg_bad,
    output logic [3:0] avg_ok,
    output logic       lt_u,
    output logic       lt_s,
    output logic [3:0] half_u,
    output logic [3:0] half_s,
    output logic [7:0] wide_u,
    output logic [7:0] wide_s
);
    assign sum4    = a + b;
    assign sum5    = a + b;
    assign avg_bad = (a + b) >> 1;
    assign avg_ok  = 4'(({1'b0, a} + {1'b0, b}) >> 1);
    assign lt_u    = a < b;
    assign lt_s    = $signed(a) < b;
    assign half_u  = a >> 1;
    assign half_s  = a >>> 1;
    assign wide_u  = {4'b0000, a};
    assign wide_s  = {{4{a[3]}}, a};
endmodule
