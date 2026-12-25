// 二选一，写成过程块：sel 为 0 时输出 a，为 1 时输出 b
module mux2 (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    always_comb begin
        if (sel) y = b;
        else     y = a;
    end
endmodule
