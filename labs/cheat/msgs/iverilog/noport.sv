// 找：is not a port of
// 意思：端口名写错了，或者模块改过端口
// 办法：去看那个模块的端口表
module t (input logic clk, input logic [7:0] d, output logic [7:0] q);
    reg_w u (.clock(clk), .d, .q);
endmodule
