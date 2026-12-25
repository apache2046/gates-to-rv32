// 找：%Warning-PINMISSING
// 意思：例化时有端口没有接
// 办法：接上；故意不接的写 `.名字()`
// 参数：rtl/counter.sv
module t (input logic clk, rst, output logic [3:0] cnt);
    counter u (.clk, .rst, .en(1'b1), .cnt);
endmodule
