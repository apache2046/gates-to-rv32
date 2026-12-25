// 工具：Yosys
// 现象：不认
// 说明：在 `generate` 的块里声明多维打包的向量
// 改法：挪到模块里、`generate` 外面声明
module t #(parameter int N = 2) (input logic [7:0] a, output logic [7:0] y);
    if (N == 2) begin : g_two
        logic [1:0][3:0] p;
        assign p = a;
        assign y = {p[0], p[1]};
    end
endmodule
