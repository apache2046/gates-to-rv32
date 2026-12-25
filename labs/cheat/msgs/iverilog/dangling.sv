// 找：dangling input port
// 意思：例化时有一个输入没有接
// 办法：接上它。故意不接的写 `.名字()`，至少看得出是故意的
module t (input logic clk, output logic [3:0] cnt, output logic wrap);
    counter u (.clk, .en(1'b1), .cnt, .wrap);
endmodule
