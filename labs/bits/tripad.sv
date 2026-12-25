// 双向引脚：oe 为 1 时往外送 out，为 0 时松手，让线那头的器件来驱动。随时都能读线上的值
`timescale 1ns/1ps
module tripad (
    input  logic out,
    input  logic oe,            // output enable：现在轮到我说话
    output logic in,
    inout  wire  pad
);
    assign pad = oe ? out : 1'bz;
    assign in  = pad;
endmodule
