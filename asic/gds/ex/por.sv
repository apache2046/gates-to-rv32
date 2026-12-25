// 练习：给芯片写复位。make grade-por
//   · 引脚 rst_pin_n 变成 0，rst 马上变成 1，不等时钟（刚上电时时钟可能还没有起来）
//   · 引脚放开以后，rst 跟着时钟沿放开，不能在两个时钟沿中间放开
//   · 触发器上电时停在 0 还是 1 说不准，哪一种都要能复位
module por (
    input  logic clk,
    input  logic rst_pin_n,
    output logic rst
);
    // 先写了最直接的一种。它错在哪？
    assign rst = !rst_pin_n;
endmodule
