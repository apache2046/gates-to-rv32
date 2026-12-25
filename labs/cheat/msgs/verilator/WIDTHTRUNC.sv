// 找：%Warning-WIDTHTRUNC
// 意思：右边比左边宽，高位被截掉了
// 办法：确实不要高位，就写明：`4'(x)` 或者 `x[3:0]`
module t (input logic [7:0] a, output logic [3:0] y);
    assign y = a;
endmodule
