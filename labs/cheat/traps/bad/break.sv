// 工具：Yosys
// 现象：不认
// 说明：组合逻辑的循环里写 `break`、`continue`
// 改法：用一个标志位：找到以后就不再改
module t (input logic [7:0] a, output logic [2:0] y);
    always_comb begin
        y = '0;
        for (int i = 0; i < 8; i++) if (a[i]) begin y = 3'(i); break; end
    end
endmodule
