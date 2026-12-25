// 找：is not part of the design
// 意思：用到的模块没有读进来
// 办法：把它也写进 `read_verilog`
module t (input logic a, output logic y);
    inverter u (.a(a), .y(y));
endmodule
