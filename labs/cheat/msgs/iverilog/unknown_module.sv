// 找：Unknown module type
// 意思：用到的模块没有找到
// 办法：多半是漏了一个文件：把定义它的 `.sv` 也写进命令里，或者用 `-y 目录 -Y .sv` 让它自己找
module t (input logic a, output logic y);
    inverter u (.a, .y);
endmodule
