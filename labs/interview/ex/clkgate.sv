// 练习 clkgate：时钟门控单元
//   gclk 是 clk 的一份拷贝，但只有“要用”的周期才跳：
//   1. en 在 clk 上升沿之前是 1，这个周期的 gclk 就有一个完整的高脉冲；是 0，这个周期 gclk 一直是低。
//   2. en 由别的逻辑算出来，clk 为高、为低的时候都可能变，变了又变回去也有可能（毛刺）。
//      不管怎么变，gclk 上都不许出现半截的脉冲。
//   3. en 只要赶在上升沿之前到就行，不许要求它再提前半个周期。
module clkgate (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    // 一个与门，平时看着没问题。试试看测试台怎么说，然后换掉它
    assign gclk = clk & en;
endmodule
