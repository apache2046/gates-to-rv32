// 工具：Yosys
// 现象：不认
// 说明：`foreach`
// 改法：写成普通的 `for`
module t (input logic [7:0] a, output logic [3:0] y);
    always_comb begin
        y = '0;
        foreach (a[i]) y = y + 4'(a[i]);
    end
endmodule
