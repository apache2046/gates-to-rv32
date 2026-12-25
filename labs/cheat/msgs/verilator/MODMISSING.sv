// 找：Cannot find file containing module
// 意思：用到的模块没有找到
// 办法：漏了文件。`-y 目录` 或 `-I目录` 让它自己找
module t (input logic a, output logic y);
    inverter u (.a, .y);
endmodule
