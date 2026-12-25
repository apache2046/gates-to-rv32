// 找：%Warning-UNDRIVEN
// 意思：有人用，却没有人给它赋值
// 办法：多半是漏写了一句，或者名字打错了
module t (input logic a, output logic y);
    logic n;
    assign y = a & n;
endmodule
