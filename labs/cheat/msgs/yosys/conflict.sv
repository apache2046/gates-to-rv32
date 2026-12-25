// 找：multiple conflicting drivers
// 意思：同一根线有两个驱动
// 办法：合成一处
module t (input logic a, b, output wire y);
    assign y = a;
    assign y = b;
endmodule
