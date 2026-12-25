// 工具：Yosys
// 现象：不认
// 说明：非打包的数组当端口
// 改法：改成打包的：`logic [3:0][7:0] a`
module t (input logic [7:0] a [4], input logic [1:0] i, output logic [7:0] y);
    assign y = a[i];
endmodule
