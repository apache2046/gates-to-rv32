// 找：Identifier `.*' is implicitly declared
// 意思：没有声明过的名字，按一根没人驱动的 1 位线处理。*危险*：它只警告一句，照样往下做
// 办法：查拼写。`$urandom` 这类不能综合的函数、`always_comb` 里声明的结构体，也会落到这一句
module t (input logic a, output logic y);
    assign y = a & bb;
endmodule
