// 两级同步器：把另一个时钟域来的（或者按键这类和时钟无关的）1 位信号带进来
module sync2 (
    input  logic clk,
    input  logic d,                             // 要直接来自触发器，中间不能有组合逻辑
    output logic q
);
    (* async_reg = "true" *) logic [1:0] ff;    // 提醒布局工具：两只触发器要紧挨着放

    always_ff @(posedge clk) ff <= {ff[0], d};

    assign q = ff[1];                           // 第一只可能亚稳，只用第二只的输出
endmodule
