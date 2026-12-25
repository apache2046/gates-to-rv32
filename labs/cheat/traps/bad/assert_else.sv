// 工具：Yosys
// 现象：不认
// 说明：设计里的 `assert (…) else $error(…)`
// 改法：放进单独的检查模块；或者用 `ifndef YOSYS` 包起来，这个宏 Yosys 自己会定义
module t (input logic clk, a, b, output logic y);
    assign y = a & b;
    always @(posedge clk) assert (!(a && b)) else $error("a, b");
endmodule
