// 二选一，只用与、或、非
module mux2_gates (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    // sel = 0 时左边的括号等于 a、右边的等于 0；sel = 1 时正好反过来
    assign y = (a & ~sel) | (b & sel);
endmodule
