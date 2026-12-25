// 二选一，拆成两个块来写
module mux2 (
    input  logic a,
    input  logic b,
    input  logic sel,
    output logic y
);
    always_comb if (sel)  y = b;
    always_comb if (!sel) y = a;
endmodule
