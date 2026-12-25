// 找：expects \d+ bit
// 意思：接上去的线和端口不一样宽。它只警告，然后补 0 或者截掉
// 办法：把两边的位宽改成一样
module t (input logic clk, input logic [3:0] d, output logic [7:0] q);
    reg_w #(.W(8)) u (.clk, .d, .q);
endmodule
