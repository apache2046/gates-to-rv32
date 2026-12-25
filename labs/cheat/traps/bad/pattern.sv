// 工具：Yosys
// 现象：不认
// 说明：赋值模式 `'{default: '0}`
// 改法：数组改成打包的，写 `'0`；一定要非打包的，就用循环
module t (input logic clk, rst, input logic [7:0] d, output logic [7:0] y);
    logic [7:0] m [4];
    always_ff @(posedge clk) if (rst) m <= '{default: '0}; else m[0] <= d;
    assign y = m[0];
endmodule
