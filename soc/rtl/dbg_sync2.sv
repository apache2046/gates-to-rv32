// 两级同步器：d 来自另一个时钟，q 可以在 clk 这个时钟域里放心使用，晚 1 到 2 个周期。
// d 必须直接来自一只触发器。第一级可能在时钟沿上犹豫，除了第二级，谁也不许用它。
// 单独成一个模块，是因为测试台和形式验证要把它换成“会抛硬币”的模型。
module dbg_sync2 (
    input  logic clk,
    input  logic d,
    output logic q
);
    logic m;
    always_ff @(posedge clk) begin
        m <= d;
        q <= m;
    end
endmodule
