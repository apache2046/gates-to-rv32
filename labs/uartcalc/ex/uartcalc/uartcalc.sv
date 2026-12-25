// 串口计算器的顶层。ex/m2、ex/m3、ex/m4 里的文件会一起编译；多出来的文件放在这个目录里就行。
module uartcalc #(
    parameter int CLKS_PER_BIT = 104        // 时钟频率 ÷ 波特率：12 MHz ÷ 115200
) (
    input  logic clk,
    input  logic rst,
    input  logic rx,
    output logic tx
);
    assign tx = 1'b1;                       // 换成你的电路
endmodule
