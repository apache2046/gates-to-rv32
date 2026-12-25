// 找：%Warning-IMPLICIT
// 意思：名字没有声明过，它按 1 位的线处理
// 办法：查拼写；文件开头写 `default_nettype none`，让它变成错误
// 参数：rtl/reg_w.sv
module t (input logic clk, input logic [7:0] d, output logic [7:0] q);
    reg_w u (.clk(clkk), .d, .q);
endmodule
