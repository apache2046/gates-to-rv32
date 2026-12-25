// 找：Some design elements have no explicit time unit
// 意思：有的文件写了 `timescale`，有的没有
// 办法：没有延时的设计文件不受影响，加 `-Wno-timescale` 关掉；测试台都要写
// 参数：rtl/reg_w.sv
`timescale 1ns/1ps
module t (input logic clk, input logic [7:0] d, output logic [7:0] q);
    reg_w u (.clk, .d, .q);
endmodule
