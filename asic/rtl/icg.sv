// 时钟门控单元（integrated clock gate，ICG）的行为模型，仿真时用。
// clk 为低时把使能 en 锁住，再和 clk 相与：en 在 clk 为高时怎么跳都传不过去，gclk 上不会有毛刺。
// 综合时换成 cells/icg_<工艺库>.sv，那里直接例化库里现成的门控单元。模块名和端口完全相同。
module icg (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    logic en_l;
    always_latch
        if (!clk) en_l = en;
    assign gclk = clk & en_l;
endmodule
