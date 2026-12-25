// clkgate 的参考答案：一个低电平透明的锁存器，加一个与门
module clkgate (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    logic en_q;

    // clk 为低时门开着，en 怎么变都无所谓，因为这时与门的输出本来就是 0；
    // clk 一变高，门就关上，en_q 在整个高电平期间一动不动，脉冲不会被切断
    always_latch begin
        if (!clk) en_q = en;
    end

    assign gclk = clk & en_q;
endmodule
