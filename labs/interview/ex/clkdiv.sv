// 练习 clkdiv：任意整数分频，占空比正好一半
//   1. q 的周期是 clk 周期的 N 倍，高和低各占一半，N 是奇数时也一样（这时高电平是半个 clk 周期的奇数倍）。
//   2. q 上不许有毛刺。
//   3. N 不小于 2。q 从高还是从低开始，不作要求。
module clkdiv #(
    parameter int N = 3
) (
    input  logic clk,
    input  logic rst,
    output logic q
);
    // 下面是二分频，N = 2 时是对的。改成对任意的 N 都对
    always_ff @(posedge clk) begin
        if (rst) q <= 1'b0;
        else     q <= ~q;
    end
endmodule
