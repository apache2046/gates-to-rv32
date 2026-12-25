// 带同步复位和使能的触发器，复位说了算：
//   rst = 1            下一个值是 0，不管 en 是什么
//   rst = 0，en = 1    下一个值是 d
//   rst = 0，en = 0    保持
`timescale 1ns/1ps
module ff_rst_en (
    input  logic clk,
    input  logic rst,
    input  logic en,
    input  logic d,
    output logic q
);
    logic next;

    assign next = rst ? 1'b0 : (en ? d : q);        // 说了算的写在最外面，先问它

    ff_d u (.clk(clk), .d(next), .q(q));
endmodule
