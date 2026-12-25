// 练习 gate：16 级、每级 16 位的延迟线。en 为 1 时整体往后挪一级，平均八个周期才有一次。
// 现在时钟每个周期都送到 256 只触发器。改成用时钟门控单元，让它们只在 en 为 1 时收到时钟：
//     icg 名字 (.clk (clk), .en (使能), .gclk (门控后的时钟));
// 判题：功能不变，合计功耗不超过 150 µW（综合时不开自动门控）。
module tapline (
    input  logic        clk,
    input  logic        en,
    input  logic [15:0] d,
    output logic [15:0] q
);
    logic [15:0] tap [16];

    always_ff @(posedge clk) begin
        if (en) begin
            tap[0] <= d;
            for (int i = 1; i < 16; i++) tap[i] <= tap[i-1];
        end
    end
    assign q = tap[15];
endmodule
