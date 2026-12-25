// 找：%Warning-WIDTHEXPAND
// 意思：两边不一样宽，窄的那边补了 0
// 办法：常数写上位宽；想要进位，先把操作数加宽一位
module t (input logic [3:0] a, input logic [7:0] b, output logic y);
    assign y = (a == b);
endmodule
