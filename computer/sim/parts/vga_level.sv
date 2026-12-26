// VGA 的一种颜色：芯片的两只脚各接一个电阻，汇到一点，再进显示器的 75 欧姆。这里算出那一点是多少伏。
// 数字仿真器不会算电压：两个电阻都当成一根线的话，两位不一样时就是两边在打架，读出来是 x。所以这一小块电路单独写一个模型。
//   volts = 各路电流之和 ÷ 各路电导之和。引脚自己还有大约 20 欧姆（Lattice 的 IBIS 模型），和外面的电阻串在一起
// 390 和 820 欧姆：0、0.232、0.474、0.706 伏，正好是 0.7 伏的 0、1/3、2/3、全部。
// 电阻焊错了，或者芯片的引脚推不动（比如选了 4 毫安的 IO 单元，它有大约 400 欧姆），电压就不对，显示器的模型会说出来。
`timescale 1ns/1ps
module vga_level #(
    parameter real OHMS_HI = 390.0,          // 高位的电阻
    parameter real OHMS_LO = 820.0,          // 低位的
    parameter real ROUT    = 20.0,           // 引脚的内阻
    parameter real LOAD    = 75.0,
    parameter real VDD     = 3.3
) (
    input  wire hi,
    input  wire lo,
    output real volts
);
    real a, b;                               // 两路的电导；没有人推的引脚（复位、配置的时候）当成断开
    always @(hi or lo) begin
        a = (hi === 1'bz) ? 0.0 : 1.0 / (OHMS_HI + ROUT);
        b = (lo === 1'bz) ? 0.0 : 1.0 / (OHMS_LO + ROUT);
        if (hi === 1'bx || lo === 1'bx) volts = -1.0;                        // 不知道
        else volts = VDD * ((hi === 1'b1 ? a : 0.0) + (lo === 1'b1 ? b : 0.0)) / (a + b + 1.0 / LOAD);
    end
    initial volts = 0.0;
endmodule
