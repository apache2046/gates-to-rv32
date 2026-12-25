// 找：is used but has no driver
// 意思：这根线有人用，没人给值
// 办法：漏写了一句，或者名字打错了
module t (input logic a, output logic y);
    logic n;
    assign y = a & n;
endmodule
