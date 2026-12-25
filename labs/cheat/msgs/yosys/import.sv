// 找：syntax error, unexpected TOK_IMPORT
// 意思：自带的前端不认这种写法。它认得的 SystemVerilog 只是一部分
// 办法：照[[#traps|工具的坑]]改写，或者换成 `read_slang`
module t
    import alu_pkg::*;
(input logic a, output logic y);
    assign y = a;
endmodule
