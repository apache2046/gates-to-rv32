// 四态逻辑演示：同一组输入分别送进与、或、异或和选择器，外加一个三态输出
module fourstate (
    input  logic a,
    input  logic b,
    input  logic s,
    input  logic en,
    output logic y_and,
    output logic y_or,
    output logic y_xor,
    output logic y_mux,
    output wire  y_tri
);
    assign y_and = a & b;
    assign y_or  = a | b;
    assign y_xor = a ^ b;
    assign y_mux = s ? a : b;
    assign y_tri = en ? a : 1'bz;    // en=0 时“松手”：这根线没人驱动
endmodule
