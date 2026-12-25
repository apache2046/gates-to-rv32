// 找：syntax error
// 意思：从这里起读不懂了。真正的错常常在*前一行*
// 办法：看上一行是不是少了分号，或者 `begin`、`end` 没配对；一个错会引出一串，先只改第一个
module t (input logic a, b, output logic y);
    logic n
    assign n = a & b;
    assign y = n;
endmodule
