// 工具：Yosys
// 现象：不认
// 说明：类型当参数：`parameter type T = …`
// 改法：只传位宽：`parameter int W = 8`
module t #(parameter type T = logic [7:0]) (input logic clk, input T d, output T q);
    always_ff @(posedge clk) q <= d;
endmodule
