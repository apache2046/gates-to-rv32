// 练习 swatch：能用的秒表。显示 分分:秒秒.百分秒，六位十进制，每位一个 4 位的输出。
//   ss ：启停键。每来一个脉冲（一个周期宽），在“走”和“停”之间切换；复位之后是停
//   clr：清零键。来一个脉冲，六位数字全部回到 0，不改变正在走还是停
//   数到 59:59.99 之后回到 00:00.00
module swatch #(
    parameter int DIV = 250000           // 多少个时钟周期算 0.01 秒（25 MHz 的时钟）
) (
    input  logic       clk,
    input  logic       rst,
    input  logic       ss,
    input  logic       clr,
    output logic [3:0] m1, m0,           // 分：十位、个位
    output logic [3:0] s1, s0,           // 秒：十位、个位
    output logic [3:0] c1, c0            // 百分秒：十位、个位
);
    // 1. 一个记住“走 / 停”的寄存器
    logic run;
    always_ff @(posedge clk) begin
        if (rst) run <= 1'b0;
        else     run <= run;
    end

    // 2. 分频：run 为 1 时，每 DIV 个周期给一个 tick（可以用 modn，它在 ../modn.sv 里，检查时会一起编译）
    // 3. 六位数字：谁的 en 接谁的 carry？哪几位是模 6？
    // 4. clr 怎么接最省事？

    assign {m1, m0, s1, s0, c1, c0} = '0;
endmodule
